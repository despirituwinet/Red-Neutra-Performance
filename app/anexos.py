"""Documentos adicionales del proyecto (Anexo 1, Anexo 2…): se guardan en Documento/Anexos/ y complementan el DFT.

Se acepta cualquier formato y cualquier cantidad. De los que tienen texto (Word, PDF, Excel, PowerPoint, texto)
se extrae el contenido para el análisis; las imágenes y los formatos sin lectura quedan guardados y citados.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import shutil
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

from app import dft, storage
from app.estado import Proyecto, lock

IMAGENES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".svg"}
TEXTO = {".md", ".txt", ".json", ".xml", ".html", ".htm", ".sql", ".yaml", ".yml", ".log"}
ANTIGUOS = {".doc": ".docx", ".xls": ".xlsx", ".ppt": ".pptx"}
MAX_FILAS = 1000   # por hoja de Excel o CSV; el recorte se avisa en la app y en el texto


def carpeta(p: Proyecto) -> Path:
    return p.dir / "Documento" / "Anexos"


def lista(p: Proyecto) -> list[dict]:
    return p.data.get("anexos") or []


def nombre_seguro(nombre: str) -> str:
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", re.split(r"[\\/]", nombre or "")[-1]).strip(" .")
    ruta = Path(base or "anexo")
    return ruta.stem[:80].rstrip(" .") + ruta.suffix[:10]


def huella(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def guardar(p: Proyecto, nombre: str, datos: bytes, analista: str) -> dict | None:
    """Guarda un anexo. Devuelve None si ya existe uno con el mismo nombre y contenido."""
    nombre, h = nombre_seguro(nombre), huella(datos)
    with lock(p.slug):
        actuales = lista(p)
        if any(a["original"] == nombre and a["huella"] == h for a in actuales):
            return None
        usados = {a["nombre"].lower() for a in actuales}
        ruta, final, i = Path(nombre), nombre, 2
        while final.lower() in usados:   # mismo nombre, otro contenido: no se pisa el anterior
            final, i = f"{ruta.stem} ({i}){ruta.suffix}", i + 1
        destino = carpeta(p) / final
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(datos)
        storage.sincronizar_archivo(destino)
        a = {"id": uuid.uuid4().hex[:8], "nombre": final, "original": nombre, "huella": h, "tamano": len(datos),
             "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"), "analista": analista,
             "lectura": "pendiente", "detalle": "", "analizado": False}
        p.data["anexos"] = actuales + [a]
        p.guardar()
        return a


def quitar(p: Proyecto, aid: str) -> bool:
    """Lo saca del proyecto; el archivo se mueve a Anexos/_quitados por si hace falta recuperarlo."""
    with lock(p.slug):
        a = next((x for x in lista(p) if x["id"] == aid), None)
        if a is None:
            return False
        origen = carpeta(p) / a["nombre"]
        if origen.exists():
            destino = carpeta(p) / "_quitados" / f"{a['id']}_{a['nombre']}"
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(origen), str(destino))
        shutil.rmtree(_texto(p, a).parent, ignore_errors=True)
        p.data["anexos"] = [x for x in lista(p) if x["id"] != aid]
        p.guardar()
        return True


# ------------------------------------------------------------------ lectura
def _texto(p: Proyecto, a: dict) -> Path:
    return carpeta(p) / "_texto" / a["id"] / "texto.md"


def leer_pendientes(p: Proyecto, log=lambda _: None):
    """Extrae el texto de los anexos nuevos. Un anexo ilegible no detiene el proceso: queda avisado."""
    for a in lista(p):
        if a["lectura"] != "pendiente":
            continue
        archivo, ext = carpeta(p) / a["nombre"], Path(a["nombre"]).suffix.lower()
        storage.bajar(archivo)
        destino = _texto(p, a)
        if ext in IMAGENES:
            a.update(lectura="imagen", detalle="Imagen: se guarda y se cita, pero su contenido no se lee")
        else:
            try:
                destino.parent.mkdir(parents=True, exist_ok=True)
                texto, avisos = _extraer(archivo, ext, destino.parent)
                if len(texto.strip()) < 10:
                    raise ValueError("no tiene texto (¿documento escaneado?)" if ext == ".pdf" else "no tiene texto")
                destino.write_text(texto, encoding="utf-8")
                storage.sincronizar_archivo(destino)
                a.update(lectura="ok", detalle="; ".join(avisos))
            except ValueError as e:
                a.update(lectura="sin_lectura", detalle=f"No se analiza: {e}")
            except Exception as e:  # noqa: BLE001  archivo dañado, protegido con clave…
                a.update(lectura="sin_lectura",
                         detalle=f"No se analiza: no se pudo abrir (¿dañado o con contraseña?) [{type(e).__name__}]")
        log(f"Anexo {a['nombre']}: " + (a["detalle"] or "leído"))
    with lock(p.slug):
        p.guardar()


def _extraer(f: Path, ext: str, trabajo: Path) -> tuple[str, list[str]]:
    if ext == ".docx":
        return dft._docx_python(f, trabajo), _aviso_imagenes(f, "word/media/")
    if ext == ".pdf":
        from pypdf import PdfReader
        paginas = [x.extract_text() or "" for x in PdfReader(str(f)).pages]
        vacias = [str(i) for i, t in enumerate(paginas, 1) if not t.strip()]
        texto = "\n\n".join(f"<!-- página {i} -->\n{t}" for i, t in enumerate(paginas, 1)) if len(vacias) < len(paginas) else ""
        return texto, [f"páginas sin texto: {', '.join(vacias[:15])}{'…' if len(vacias) > 15 else ''}"] if vacias else []
    if ext in (".xlsx", ".xlsm"):
        return _excel(f)
    if ext == ".csv":
        crudo = _decodificar(f)
        try:
            dialecto = csv.Sniffer().sniff(crudo[:5000], ",;\t|")
        except csv.Error:
            dialecto = csv.excel
        texto, total = _tabla(csv.reader(io.StringIO(crudo), dialecto))
        return texto, _aviso_filas("", total)
    if ext == ".pptx":
        return _powerpoint(f), _aviso_imagenes(f, "ppt/media/")
    if ext in TEXTO:
        return _decodificar(f), []
    if ext in ANTIGUOS:
        raise ValueError(f"formato antiguo {ext}; guárdalo como {ANTIGUOS[ext]} y vuelve a subirlo")
    raise ValueError(f"el formato {ext or 'sin extensión'} no se puede leer; queda guardado en el proyecto")


def _decodificar(f: Path) -> str:
    datos = f.read_bytes()
    if datos[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return datos.decode("utf-16")
    try:
        return datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        return datos.decode("cp1252", errors="replace")


def _aviso_imagenes(f: Path, prefijo: str) -> list[str]:
    with zipfile.ZipFile(f) as z:
        n = sum(x.startswith(prefijo) for x in z.namelist())
    return [f"trae {n} imagen{'es' if n > 1 else ''} cuyo contenido no se lee"] if n else []


def _aviso_filas(hoja: str, total: int) -> list[str]:
    donde = f"{hoja}: " if hoja else ""
    return [f"{donde}se incluyen {MAX_FILAS} de {total} filas"] if total > MAX_FILAS else []


def _tabla(filas) -> tuple[str, int]:
    """Tabla Markdown sin filas vacías ni columnas vacías al final; devuelve también el total de filas."""
    utiles, total = [], 0
    for fila in filas:
        celdas = ["" if v is None else re.sub(r"\s*\n\s*", " ", str(v)).replace("|", "/").strip() for v in fila]
        while celdas and not celdas[-1]:
            celdas.pop()
        if not celdas:
            continue
        total += 1
        if total <= MAX_FILAS:
            utiles.append(celdas)
    if not utiles:
        return "", 0
    ancho = max(map(len, utiles))
    lineas = ["| " + " | ".join(c + [""] * (ancho - len(c))) + " |" for c in utiles]
    lineas.insert(1, "|" + "---|" * ancho)
    if total > MAX_FILAS:
        lineas.append(f"\n(Se muestran {MAX_FILAS} de {total} filas)")
    return "\n".join(lineas), total


def _excel(f: Path) -> tuple[str, list[str]]:
    import openpyxl
    partes, avisos = [], []
    wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:
            ws.reset_dimensions()
            texto, total = _tabla(ws.iter_rows(values_only=True))
            if texto:
                partes.append(f"### Hoja: {ws.title}\n\n{texto}")
                avisos += _aviso_filas(f"hoja {ws.title}", total)
    finally:
        wb.close()   # en Windows, sin esto el archivo queda bloqueado
    return "\n\n".join(partes), avisos + _aviso_imagenes(f, "xl/media/")


def _powerpoint(f: Path) -> str:
    from lxml import etree
    a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    partes = []
    with zipfile.ZipFile(f) as z:
        laminas = [n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        for n in sorted(laminas, key=lambda x: int(re.search(r"\d+", x)[0])):
            raiz = etree.fromstring(z.read(n), etree.XMLParser(resolve_entities=False))
            parrafos = ["".join(t.text or "" for t in x.iter(a + "t")) for x in raiz.iter(a + "p")]
            texto = "\n".join(t for t in parrafos if t.strip())
            if texto:
                partes.append(f"### Lámina {re.search(r'[0-9]+', n)[0]}\n\n{texto}")
    return "\n\n".join(partes)


# ------------------------------------------------------------------ para el análisis
def bloque(p: Proyecto) -> str:
    """Texto de los anexos para la IA; "" si el proyecto no tiene. Los marca como incluidos en el análisis."""
    partes = []
    for a in lista(p):
        if a["lectura"] == "ok":
            f = _texto(p, a)
            storage.bajar(f)
            nota = f"(Nota: {a['detalle']})\n" if a["detalle"] else ""
            partes.append(f'<anexo nombre="{a["nombre"]}">\n{nota}{f.read_text(encoding="utf-8")}\n</anexo>')
        else:
            tipo = "imagen" if a["lectura"] == "imagen" else "archivo sin texto legible"
            partes.append(f'<anexo nombre="{a["nombre"]}">\n({tipo}: su contenido no está incluido aquí)\n</anexo>')
        a["analizado"] = True
    if not partes:
        return ""
    with lock(p.slug):
        p.guardar()
    return "\n\n".join(partes)


def para_adjuntar(p: Proyecto) -> list[str]:
    """Anexos que la IA solo puede ver si la persona los adjunta en el chat (modo manual)."""
    return [a["nombre"] for a in lista(p) if a["lectura"] != "ok"]
