"""Conversión del DFT (.docx, .pdf, .md, .txt) a Markdown, con imágenes en Documento/media/."""
import re
import shutil
import subprocess
from pathlib import Path


def a_markdown(origen: Path, destino_dir: Path) -> Path:
    destino = destino_dir / (origen.stem + ".md")
    ext = origen.suffix.lower()
    if ext in (".md", ".txt"):
        if origen.resolve() != destino.resolve():
            shutil.copyfile(origen, destino)
    elif ext == ".docx":
        if shutil.which("pandoc"):
            subprocess.run(["pandoc", str(origen.name), "-t", "gfm", "--wrap=none",
                            "--extract-media=.", "-o", destino.name],
                           cwd=destino_dir, check=True, capture_output=True, timeout=300)
        else:
            destino.write_text(_docx_python(origen), encoding="utf-8")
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


def _docx_python(origen: Path) -> str:
    """Respaldo sin pandoc: títulos, párrafos y tablas en el orden del documento."""
    from docx import Document
    doc = Document(str(origen))
    out = []
    cuerpo = doc.element.body
    for hijo in cuerpo.iterchildren():
        tag = hijo.tag.rsplit("}", 1)[-1]
        if tag == "p":
            from docx.text.paragraph import Paragraph
            p = Paragraph(hijo, doc)
            t = p.text.strip()
            if not t:
                continue
            estilo = (p.style.name or "").lower() if p.style is not None else ""
            m = re.search(r"(heading|título|titulo)\s*(\d)", estilo)
            out.append(("#" * int(m.group(2)) + " " + t) if m else t)
        elif tag == "tbl":
            from docx.table import Table
            tabla = Table(hijo, doc)
            filas = [[c.text.strip().replace("\n", " ").replace("|", "/") for c in f.cells] for f in tabla.rows]
            if filas:
                out.append("| " + " | ".join(filas[0]) + " |")
                out.append("|" + "---|" * len(filas[0]))
                out += ["| " + " | ".join(f) + " |" for f in filas[1:]]
        out.append("")
    return "\n".join(out)
