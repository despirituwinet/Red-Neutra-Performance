"""Conversión del DFT (.docx, .pdf, .md, .txt) a Markdown, con imágenes en Documento/media/."""
import os
import re
import shutil
import subprocess
from pathlib import Path

_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_BLIP = "{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
_IMAGEDATA = "{urn:schemas-microsoft-com:vml}imagedata"


def a_markdown(origen: Path, destino_dir: Path) -> Path:
    destino = destino_dir / (origen.stem + ".md")
    ext = origen.suffix.lower()
    if ext in (".md", ".txt"):
        if origen.resolve() != destino.resolve():
            shutil.copyfile(origen, destino)
    elif ext == ".docx":
        # En Render (512 MB) pandoc ocupa más de 400 MB con un DFT grande y la app se reinicia
        if shutil.which("pandoc") and not os.getenv("RENDER"):
            subprocess.run(["pandoc", str(origen.name), "-t", "gfm", "--wrap=none",
                            "--extract-media=.", "-o", destino.name],
                           cwd=destino_dir, check=True, capture_output=True, timeout=300)
        else:
            destino.write_text(_docx_python(origen, destino_dir), encoding="utf-8")
    elif ext == ".pdf":
        from pypdf import PdfReader
        paginas = [p.extract_text() or "" for p in PdfReader(str(origen)).pages]
        destino.write_text("\n\n".join(f"<!-- página {i+1} -->\n{t}" for i, t in enumerate(paginas)),
                           encoding="utf-8")
    else:
        raise ValueError(f"Formato no soportado: {ext}. Usa .docx, .pdf o .md")
    texto = destino.read_text(encoding="utf-8")
    if len(texto.strip()) < 200:
        raise ValueError("El DFT convertido está casi vacío (¿PDF escaneado?). Sube el .docx original.")
    return destino


def _imagenes_docx(el, doc, media: Path) -> str:
    """Guarda en media/ las imágenes que contiene el elemento y devuelve sus referencias Markdown."""
    refs = []
    for n in el.iter():
        if n.tag == _BLIP:
            rid = n.get(_REL + "embed")
        elif n.tag == _IMAGEDATA:  # imágenes de versiones antiguas de Word
            rid = n.get(_REL + "id")
        else:
            continue
        parte = doc.part.related_parts.get(rid) if rid else None
        if parte is None:  # imagen enlazada a un archivo externo: no viene dentro del .docx
            continue
        nombre = Path(str(parte.partname)).name
        media.mkdir(parents=True, exist_ok=True)
        (media / nombre).write_bytes(parte.blob)
        ref = f"![Imagen](media/{nombre})"
        if ref not in refs:
            refs.append(ref)
    return " ".join(refs)


def _docx_python(origen: Path, destino_dir: Path) -> str:
    """Respaldo sin pandoc: títulos, párrafos, tablas e imágenes (en media/) en el orden del documento."""
    from docx import Document
    doc = Document(str(origen))
    media = destino_dir / "media"
    out = []
    cuerpo = doc.element.body
    for hijo in cuerpo.iterchildren():
        tag = hijo.tag.rsplit("}", 1)[-1]
        if tag == "p":
            from docx.text.paragraph import Paragraph
            p = Paragraph(hijo, doc)
            t = p.text.strip()
            imgs = _imagenes_docx(hijo, doc, media)
            if not t:
                if imgs:
                    out += [imgs, ""]
                continue
            estilo = (p.style.name or "").lower() if p.style is not None else ""
            m = re.search(r"(heading|título|titulo)\s*(\d)", estilo)
            out.append(("#" * int(m.group(2)) + " " + t) if m else t)
            if imgs:
                out += ["", imgs]
        elif tag == "tbl":
            from docx.table import Table
            tabla = Table(hijo, doc)
            filas, vistas = [], set()
            for f in tabla.rows:
                fila = []
                for c in f.cells:
                    t = c.text.strip().replace("\n", " ").replace("|", "/")
                    if c._tc not in vistas:  # una celda combinada se repite: su imagen se cita una vez
                        vistas.add(c._tc)
                        t = f"{t} {_imagenes_docx(c._tc, doc, media)}".strip()
                    fila.append(t)
                filas.append(fila)
            if filas:
                out.append("| " + " | ".join(filas[0]) + " |")
                out.append("|" + "---|" * len(filas[0]))
                out += ["| " + " | ".join(f) + " |" for f in filas[1:]]
        out.append("")
    return "\n".join(out)
