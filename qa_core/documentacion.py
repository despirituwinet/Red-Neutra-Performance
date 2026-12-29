"""Ficha Word (.docx) por caso de prueba aprobado.

Se genera automáticamente al terminar un caso con PASS en ambiente real.
El archivo se llama como el ID del caso, por ejemplo CP19-56.docx, y se
guarda en:

    <proyecto>/Documentacion/Casos de prueba/

La información se toma de la testsuite (si está disponible) y, como
respaldo, del archivo .feature del proyecto.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

CARPETA_DOCUMENTOS = ("Documentacion", "Casos de prueba")

_CACHE_EXCEL: dict[tuple[str, float], list[dict[str, Any]]] = {}


def directorio_documentos(proyecto_dir: Path | str) -> Path:
    return Path(proyecto_dir).joinpath(*CARPETA_DOCUMENTOS)


def _texto(valor: Any) -> str:
    return "" if valor is None else str(valor).strip()


def _proyecto_meta(proyecto_dir: Path | str) -> dict[str, Any]:
    ruta = Path(proyecto_dir) / "proyecto.json"
    if not ruta.exists():
        return {}
    try:
        data = json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _filas_testsuite(proyecto_dir: Path | str) -> list[dict[str, Any]]:
    """Lee Hoja1 de la testsuite; devuelve una lista de diccionarios."""
    p = Path(proyecto_dir)
    meta = _proyecto_meta(p)
    nombre = _texto(meta.get("testsuite"))
    if not nombre:
        return []
    ruta = p / "TestSuit" / nombre
    if not ruta.exists():
        return []
    try:
        clave = (str(ruta), ruta.stat().st_mtime)
        if clave in _CACHE_EXCEL:
            return _CACHE_EXCEL[clave]
        from openpyxl import load_workbook

        wb = load_workbook(ruta, read_only=True, data_only=True)
        if "Hoja1" not in wb.sheetnames:
            wb.close()
            return []
        filas = wb["Hoja1"].iter_rows(values_only=True)
        encabezados = [_texto(c) for c in next(filas)]
        datos: list[dict[str, Any]] = []
        for fila in filas:
            if not fila or not fila[0]:
                continue
            registro = {}
            for i, encabezado in enumerate(encabezados):
                if encabezado:
                    registro[encabezado] = fila[i] if i < len(fila) else None
            datos.append(registro)
        wb.close()
        _CACHE_EXCEL[clave] = datos
        return datos
    except Exception:
        return []


def _fila_caso(proyecto_dir: Path | str, caso: str) -> dict[str, Any]:
    for fila in _filas_testsuite(proyecto_dir):
        if _texto(fila.get("Caso")) == caso:
            return fila
    return {}


def _separar_gherkin(texto: str) -> tuple[list[str], str]:
    pasos: list[str] = []
    esperado: list[str] = []
    en_esperado = False
    for linea in (texto or "").splitlines():
        s = linea.strip()
        if not s:
            continue
        if s.lower().startswith("resultado esperado:"):
            en_esperado = True
            resto = s.split(":", 1)[1].strip()
            if resto:
                esperado.append(resto)
            continue
        m = re.match(r"^(Dado|Cuando|Entonces|Y|Pero)\s+(.+)$", s, re.I)
        if m and not en_esperado:
            pasos.append(f"{m.group(1)} {m.group(2)}")
            continue
        if en_esperado and not s.startswith("#"):
            esperado.append(s)
    return pasos, " ".join(esperado).strip()


def _leer_feature(proyecto_dir: Path | str, caso: str) -> dict[str, Any]:
    """Respaldo cuando no está la testsuite (p. ej. ejecución empaquetada)."""
    p = Path(proyecto_dir)
    etiqueta = "@" + caso.replace("-", "_")
    for ruta in sorted((p / "casos" / "features").glob("*.feature")):
        try:
            lineas = ruta.read_text(encoding="utf-8").splitlines()
        except Exception:
            continue
        if not any(etiqueta in linea for linea in lineas):
            continue
        idx_tag = next(i for i, linea in enumerate(lineas) if etiqueta in linea)
        idx = idx_tag
        while idx < len(lineas) and not re.match(
            r"\s*Escenario:", lineas[idx], re.I
        ):
            idx += 1
        if idx >= len(lineas):
            continue
        titulo = re.sub(r"^\s*Escenario:\s*", "", lineas[idx], flags=re.I).strip()
        bloque: list[str] = []
        j = idx + 1
        while j < len(lineas):
            linea = lineas[j]
            if re.match(r"\s*Escenario:", linea, re.I):
                break
            if linea.strip().startswith("@CP"):
                break
            bloque.append(linea)
            j += 1
        pasos: list[str] = []
        esperado: list[str] = []
        for linea in bloque:
            s = linea.strip()
            if not s:
                continue
            if s.lower().startswith("# resultado esperado:"):
                esperado.append(s.split(":", 1)[1].strip())
                continue
            if s.startswith("#"):
                continue
            if re.match(r"^(Dado|Cuando|Entonces|Y|Pero)\s+", s, re.I):
                pasos.append(s)
        gherkin = "\n".join(pasos)
        if esperado:
            gherkin += "\n\nResultado esperado:\n" + " ".join(esperado)
        caracteristica = ""
        for linea in lineas[:idx_tag]:
            m = re.match(r"\s*Caracter[ií]stica:\s*(.+)", linea, re.I)
            if m:
                caracteristica = m.group(1).strip()
        rf = ""
        m = re.search(r"@RF[_-]?(\d+)", "\n".join(lineas), re.I)
        if m:
            rf = f"RF-{m.group(1)}"
        return {
            "Escenario": titulo,
            "Pasos Gherkin": gherkin,
            "RF": rf,
            "_caracteristica": caracteristica,
        }
    return {}


def _rf_de_caso(caso: str, referencias: str) -> str:
    m = re.match(r"CP(\d+)-", caso, re.I)
    if m:
        return f"RF-{m.group(1)}"
    m = re.search(r"RF[_-]?(\d+)", referencias or "", re.I)
    return f"RF-{m.group(1)}" if m else ""


def _referencias(referencias: str) -> tuple[str, str, str]:
    tokens = [t.strip() for t in re.split(r"[,;]", referencias or "") if t.strip()]
    rn = [t for t in tokens if "RN" in t.upper()]
    ca = [t for t in tokens if "CA" in t.upper()]
    rt = [t for t in tokens if "RT" in t.upper()]
    return (
        ", ".join(rn) or "—",
        ", ".join(ca) or "—",
        ", ".join(rt) or "—",
    )


def _variables(pasos: list[str]) -> str:
    encontradas: list[str] = []
    rx = re.compile(r'(?:dato|datos|consulta)\s+"([^"]+)"', re.I)
    for paso in pasos:
        for m in rx.finditer(paso):
            if m.group(1) not in encontradas:
                encontradas.append(m.group(1))
    return ", ".join(encontradas) or "—"


def _subtitulo(meta: dict[str, Any], feature: dict[str, Any]) -> str:
    nombre = _texto(meta.get("nombre"))
    m = re.search(r"Bloque\s*(\d+)\s*[-–:]\s*(.+)", nombre, re.I)
    if m:
        tema = re.sub(r"\s*\(RF[^)]*\).*$", "", m.group(2)).strip()
        return f"Bloque {m.group(1)} · {tema}"
    if nombre:
        return nombre
    return _texto(feature.get("_caracteristica")) or "Documentación de casos de prueba"


def _datos_documento(
    proyecto_dir: Path | str, caso: str, estado: str
) -> tuple[dict[str, str], list[str]]:
    meta = _proyecto_meta(proyecto_dir)
    fila = _fila_caso(proyecto_dir, caso)
    feature = _leer_feature(proyecto_dir, caso)
    base = {**feature, **{k: v for k, v in fila.items() if v is not None}}

    referencias = _texto(base.get("RF / CA / RN Asociado"))
    gherkin = _texto(base.get("Pasos Gherkin"))
    pasos, esperado = _separar_gherkin(gherkin)
    rn, ca, rt = _referencias(referencias)

    datos = {
        "ID de caso original": _texto(base.get("ID de caso original")) or caso,
        "RF": _texto(base.get("RF")) or _rf_de_caso(caso, referencias),
        "Tipo": _texto(base.get("Tipo")) or "Válida",
        "Escenario": _texto(base.get("Escenario")),
        "Resultado esperado": _texto(base.get("Resultado esperado")) or esperado,
        "Variables": _texto(base.get("Variables")) or _variables(pasos),
        "RN vinculadas": _texto(base.get("RN vinculadas")) or rn,
        "CA vinculados": _texto(base.get("CA vinculados")) or ca,
        "RT vinculadas": _texto(base.get("RT vinculadas")) or rt,
        "Encargado": _texto(base.get("Asignado")) or "Sin asignar",
        "Estado": "Passed" if estado.upper() == "PASS" else "Failed" if estado.upper() == "FAIL" else estado,
    }
    return datos, pasos


def _sombreado(celda, color: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tc_pr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tc_pr.append(shd)


def _bordes(tabla) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tbl_pr = tabla._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for borde in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{borde}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "C9D3DF")
        borders.append(el)
    tbl_pr.append(borders)


def _margenes_celda(tabla) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    mar = OxmlElement("w:tblCellMar")
    for nombre, valor in (("top", 60), ("left", 100), ("bottom", 60), ("right", 100)):
        el = OxmlElement(f"w:{nombre}")
        el.set(qn("w:w"), str(valor))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tabla._tbl.tblPr.append(mar)


def _texto_celda(celda, texto: str, *, bold: bool = False, color=None, size=9.5) -> None:
    from docx.shared import Pt

    celda.text = ""
    parrafo = celda.paragraphs[0]
    parrafo.paragraph_format.space_after = Pt(0)
    run = parrafo.add_run(texto)
    run.bold = bold
    run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = color


def _pasos_celda(celda, pasos: list[str]) -> None:
    from docx.shared import Pt

    celda.text = ""
    if not pasos:
        _texto_celda(celda, "—")
        return
    for i, paso in enumerate(pasos):
        parrafo = celda.paragraphs[0] if i == 0 else celda.add_paragraph()
        parrafo.paragraph_format.space_after = Pt(2)
        run = parrafo.add_run(f"• {paso}")
        run.font.size = Pt(9.5)


def _pasos_ejecutados_celda(celda, pasos: list[dict[str, Any]]) -> None:
    from docx.shared import Pt, RGBColor

    celda.text = ""
    if not pasos:
        _texto_celda(celda, "—")
        return
    for i, paso in enumerate(pasos):
        parrafo = celda.paragraphs[0] if i == 0 else celda.add_paragraph()
        parrafo.paragraph_format.space_after = Pt(2)
        ok = bool(paso.get("ok", True))
        marca = parrafo.add_run("✓ " if ok else "✗ ")
        marca.bold = True
        marca.font.size = Pt(9.5)
        marca.font.color.rgb = (
            RGBColor(0x1E, 0x7E, 0x34) if ok else RGBColor(0xC0, 0x39, 0x2B)
        )
        texto = parrafo.add_run(paso.get("texto") or "")
        texto.font.size = Pt(9.5)
        if not ok and paso.get("error"):
            error = parrafo.add_run(f" — {paso['error']}")
            error.font.size = Pt(9)
            error.font.color.rgb = RGBColor(0xC0, 0x39, 0x2B)


def _normalizar_pasos_ejecutados(
    pasos_ejecutados, definicion: list[str], estado: str
) -> list[dict[str, Any]]:
    """Acepta los pasos del plugin o dicts; si no hay, usa la definición."""
    if pasos_ejecutados:
        salida: list[dict[str, Any]] = []
        for paso in pasos_ejecutados:
            if isinstance(paso, dict):
                salida.append(
                    {
                        "texto": _texto(paso.get("texto")),
                        "ok": bool(paso.get("ok", True)),
                        "error": _texto(paso.get("error")),
                    }
                )
            else:
                salida.append({"texto": _texto(paso), "ok": True, "error": ""})
        if salida:
            return salida
    if estado.upper() == "PASS":
        return [{"texto": paso, "ok": True, "error": ""} for paso in definicion]
    return []


def _ruta_documento(proyecto_dir: Path | str, caso: str) -> Path:
    nombre = re.sub(r'[<>:"/\\|?*]', "_", caso).strip() or "caso"
    return directorio_documentos(proyecto_dir) / f"{nombre}.docx"


def generar_caso(
    proyecto_dir: Path | str,
    caso: str,
    estado: str = "PASS",
    pasos_ejecutados=None,
) -> Path:
    """Genera/actualiza el .docx del caso y devuelve su ruta."""
    from docx import Document
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt, RGBColor

    datos, pasos = _datos_documento(proyecto_dir, caso, estado)
    ejecutados = _normalizar_pasos_ejecutados(pasos_ejecutados, pasos, estado)
    meta = _proyecto_meta(proyecto_dir)
    feature = _leer_feature(proyecto_dir, caso)

    documento = Document()
    seccion = documento.sections[0]
    seccion.top_margin = Inches(0.65)
    seccion.bottom_margin = Inches(0.65)
    seccion.left_margin = Inches(0.8)
    seccion.right_margin = Inches(0.8)

    normal = documento.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)

    documento.core_properties.title = f"Caso de prueba {caso}"
    documento.core_properties.author = "QA Automation"

    titulo = documento.add_paragraph()
    titulo.alignment = WD_ALIGN_PARAGRAPH.LEFT
    titulo.paragraph_format.space_after = Pt(2)
    run_titulo = titulo.add_run(f"Caso de prueba {caso}")
    run_titulo.bold = True
    run_titulo.font.size = Pt(21)
    run_titulo.font.color.rgb = RGBColor(0x1F, 0x1F, 0x1F)

    subtitulo = documento.add_paragraph()
    subtitulo.paragraph_format.space_after = Pt(12)
    run_sub = subtitulo.add_run(_subtitulo(meta, feature))
    run_sub.font.size = Pt(10)
    run_sub.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    tabla = documento.add_table(rows=1, cols=2)
    tabla.style = "Table Grid"
    tabla.alignment = WD_TABLE_ALIGNMENT.LEFT
    tabla.autofit = False
    _bordes(tabla)
    _margenes_celda(tabla)

    encabezado = tabla.rows[0].cells
    _texto_celda(encabezado[0], "Campo", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=10)
    _texto_celda(encabezado[1], "Detalle", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=10)
    for celda in encabezado:
        _sombreado(celda, "1F3A5F")
        celda.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

    orden = [
        "ID de caso original",
        "RF",
        "Tipo",
        "Escenario",
        "Pasos",
        "Pasos ejecutados",
        "Resultado esperado",
        "Variables",
        "RN vinculadas",
        "CA vinculados",
        "RT vinculadas",
        "Encargado",
        "Estado",
    ]
    for indice, campo in enumerate(orden, start=1):
        fila = tabla.add_row().cells
        _texto_celda(fila[0], campo, bold=True, color=RGBColor(0x1F, 0x3A, 0x5F))
        _sombreado(fila[0], "E8EDF3")
        if campo == "Pasos":
            _pasos_celda(fila[1], pasos)
        elif campo == "Pasos ejecutados":
            _pasos_ejecutados_celda(fila[1], ejecutados)
        else:
            _texto_celda(fila[1], datos.get(campo) or "—")
        if indice % 2 == 0:
            _sombreado(fila[1], "F7F9FC")
        for celda in fila:
            celda.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP

    anchos = (Inches(1.35), Inches(5.5))
    for i, ancho in enumerate(anchos):
        tabla.columns[i].width = ancho
        for celda in tabla.columns[i].cells:
            celda.width = ancho

    ruta = _ruta_documento(proyecto_dir, caso)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    documento.save(str(ruta))
    return ruta


def eliminar_caso(proyecto_dir: Path | str, caso: str) -> bool:
    """Quita la ficha si el caso deja de estar en PASS."""
    ruta = _ruta_documento(proyecto_dir, caso)
    if ruta.exists():
        ruta.unlink()
        return True
    return False


def generar_casos_aprobados(proyecto_dir: Path | str) -> list[Path]:
    """Genera fichas para todos los casos que ya figuran Passed en la testsuite."""
    generados: list[Path] = []
    for fila in _filas_testsuite(proyecto_dir):
        caso = _texto(fila.get("Caso"))
        if caso and _texto(fila.get("Estado")).upper() in ("PASSED", "PASS"):
            generados.append(generar_caso(proyecto_dir, caso, estado="PASS"))
    return generados
