"""Testsuite en Excel con el formato oficial (Hoja1 de 14 columnas + hojas de apoyo).

Reglas: estados PASS / FAIL / PENDIENTE; columna K "Automatizado Si / No" solo Si/No;
toda observación o cambio se agrega al campo Observaciones con su fecha (nunca se borra historial).
"""
from __future__ import annotations

import re
import shutil
import time
from datetime import datetime
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

COLUMNAS = ["Caso", "RF / CA / RN Asociado", "Escenario", "Pasos Gherkin", "Estado", "Observaciones",
            "Asignado", "Fecha inicio real", "Fecha fin real", "Criticidad", "Automatizado Si / No",
            "Pasos ejecutados", "Resultado real / causa", "Evidencia marcada"]
ANCHOS = [11, 16, 40, 60, 12, 50, 12, 13, 13, 10, 14, 52, 60, 50]
ESTADOS = ("PASS", "FAIL", "PENDIENTE")
VERDE = PatternFill("solid", fgColor="00463C")
CAB = Font(bold=True, color="FFFFFF")
CUERPO = Alignment(wrap_text=True, vertical="top")
FILL_ESTADO = {"PASS": "DFF3E8", "FAIL": "FFE3DD", "PENDIENTE": "FFF1C9"}


class ExcelAbierto(RuntimeError):
    pass


def hoy() -> str:
    return datetime.now().strftime("%d/%m/%Y")


def linea_obs(texto: str, tipo: str = "Observación", fecha: str | None = None) -> str:
    return f"{fecha or hoy()} – {tipo}: {texto.strip()}"


def gherkin_texto(pasos: list[dict], esperado: str) -> str:
    lineas = [f"  {p['palabra']} {p['texto'].strip()}" for p in pasos]
    return "\n".join(lineas) + f"\n\nResultado esperado:\n{esperado.strip()}"


def separar_gherkin(texto: str) -> tuple[list[tuple[str, str]], str]:
    """Columna D -> ([(palabra, texto)], resultado esperado)."""
    texto = texto or ""
    partes = re.split(r"\n\s*Resultado esperado:\s*\n?", texto, maxsplit=1)
    pasos = []
    for l in partes[0].splitlines():
        m = re.match(r"^\s*(Dado|Cuando|Entonces|Y|Pero)\s+(.+?)\s*$", l)
        if m:
            pasos.append((m.group(1), m.group(2)))
    return pasos, (partes[1].strip() if len(partes) > 1 else "")


def _cabecera(ws, columnas, anchos):
    ws.append(columnas)
    for i, c in enumerate(ws[1], start=1):
        c.fill, c.font = VERDE, CAB
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = anchos[i - 1]
    ws.freeze_panes = "A2"


def crear(destino: Path, proyecto: dict, analisis: dict, casos: list[dict], combos: dict[str, list[dict]],
          analistas: list[str]):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Hoja1"
    _cabecera(ws, COLUMNAS, ANCHOS)
    for c in casos:
        obs = [linea_obs(c["observacion_dft"], "Observación DFT")] if c.get("observacion_dft") else []
        ws.append([c["id"], c["referencias"], c["escenario"], gherkin_texto(c["pasos"], c["resultado_esperado"]),
                   "PENDIENTE", "\n".join(obs), "", None, None, c["criticidad"], "No", "", "", ""])
    _formato_cuerpo(ws)
    n = ws.max_row
    dv = DataValidation(type="list", formula1='"Si,No"', allow_blank=False, showErrorMessage=True,
                        errorTitle="Valor no permitido", error="Solo se permite Si o No")
    dv.add(f"K2:K{max(n, 2)}")
    ws.add_data_validation(dv)
    dv2 = DataValidation(type="list", formula1='"' + ",".join(ESTADOS) + '"', allow_blank=False)
    dv2.add(f"E2:E{max(n, 2)}")
    ws.add_data_validation(dv2)
    if analistas:
        dv3 = DataValidation(type="list", formula1='"' + ",".join(analistas) + '"', allow_blank=True)
        dv3.add(f"G2:G{max(n, 2)}")
        ws.add_data_validation(dv3)
    ws.auto_filter.ref = f"A1:N{n}"

    # Observaciones del DFT
    wo = wb.create_sheet("Observaciones DFT")
    _cabecera(wo, ["N°", "RF", "Tipo", "Referencia", "Descripción", "Impacto", "Pregunta al analista funcional",
                   "Estado", "Historial (con fecha)"], [5, 8, 18, 18, 60, 9, 50, 12, 50])
    for i, o in enumerate(analisis["observaciones"], start=1):
        wo.append([i, o["rf"], o["tipo"], o["referencia"], o["descripcion"], o["impacto"], o["pregunta"],
                   "Abierta", linea_obs("Registrada en el análisis del DFT")])
    _formato_cuerpo(wo)

    # Pairwise
    wp = wb.create_sheet("Pairwise")
    _cabecera(wp, ["RF", "N°", "Combinación (factor = valor)"], [8, 5, 120])
    for rf, filas in combos.items():
        for i, f in enumerate(filas, start=1):
            wp.append([rf, i, "; ".join(f"{k} = {v}" for k, v in f.items())])
    _formato_cuerpo(wp)

    # Pasos automatización (se completa al automatizar)
    wa = wb.create_sheet("Pasos automatización")
    _cabecera(wa, ["N°", "Tipo", "Frase del paso (plantilla)", "Ejemplo de uso", "Estado en la biblioteca",
                   "Casos que lo usan", "Cantidad de casos"], [5, 10, 60, 60, 24, 60, 10])

    # Resumen
    wr = wb.create_sheet("Resumen")
    _cabecera(wr, ["RF", "Requerimiento", "Casos", "Casos con observación del DFT", "Alta", "Media", "Baja"],
              [9, 60, 8, 14, 8, 8, 8])
    for req in analisis["requerimientos"]:
        cs = [c for c in casos if c["rf"] == req["rf"]]
        wr.append([req["rf"], req["titulo"], len(cs), sum(1 for c in cs if c.get("observacion_dft")),
                   sum(1 for c in cs if c["criticidad"] == "Alta"), sum(1 for c in cs if c["criticidad"] == "Media"),
                   sum(1 for c in cs if c["criticidad"] == "Baja")])
    wr.append(["Total", None, len(casos), sum(1 for c in casos if c.get("observacion_dft")),
               sum(1 for c in casos if c["criticidad"] == "Alta"), sum(1 for c in casos if c["criticidad"] == "Media"),
               sum(1 for c in casos if c["criticidad"] == "Baja")])
    wr.append([])
    wr.append(["Proyecto", f"{proyecto.get('codigo', '')} · {proyecto.get('nombre', '')} · {proyecto.get('bloque', '')}"])
    wr.append(["DFT", f"Versión {proyecto.get('version_dft', '')} · generado {hoy()}"])
    _formato_cuerpo(wr)
    wb.save(destino)


def _formato_cuerpo(ws):
    for fila in ws.iter_rows(min_row=2):
        for c in fila:
            c.alignment = CUERPO
            c.font = Font(name="Aptos Narrow", size=9)
    if ws.title == "Hoja1":
        for fila in ws.iter_rows(min_row=2):
            _pintar_estado(fila[4])


def _pintar_estado(celda):
    color = FILL_ESTADO.get(str(celda.value or "").upper())
    if color:
        celda.fill = PatternFill("solid", fgColor=color)


# ------------------------------------------------------------------ lectura
def validar(ruta: Path) -> list[str]:
    """Problemas de estructura de una testsuite subida (vacío = OK)."""
    try:
        wb = openpyxl.load_workbook(ruta)
    except Exception as e:
        return [f"No se pudo abrir el Excel: {e}"]
    if "Hoja1" not in wb.sheetnames:
        return ["Falta la hoja 'Hoja1' con los casos"]
    cab = [str(c.value or "").strip() for c in wb["Hoja1"][1]][:14]
    errores = [f"Columna {openpyxl.utils.get_column_letter(i+1)}: se esperaba '{e}' y dice '{r}'"
               for i, (e, r) in enumerate(zip(COLUMNAS, cab + [""] * 14)) if e.lower() != r.lower()]
    for fila in wb["Hoja1"].iter_rows(min_row=2, values_only=True):
        if not fila[0]:
            continue
        if fila[4] and str(fila[4]).upper() not in ESTADOS:
            errores.append(f"{fila[0]}: estado '{fila[4]}' no permitido (PASS/FAIL/PENDIENTE)")
        if fila[10] and str(fila[10]) not in ("Si", "No"):
            errores.append(f"{fila[0]}: Automatizado '{fila[10]}' no permitido (Si/No)")
    return errores[:20]


def leer_casos(ruta: Path) -> list[dict]:
    wb = openpyxl.load_workbook(ruta, read_only=True)
    out = []
    for f in wb["Hoja1"].iter_rows(min_row=2, values_only=True):
        if not f or not f[0]:
            continue
        f = list(f) + [None] * (14 - len(f))
        rf = re.match(r"CP(\d+)-", str(f[0]))
        out.append({"caso": f[0], "rf": f"RF-{rf.group(1)}" if rf else "", "referencias": f[1] or "",
                    "escenario": f[2] or "", "gherkin": f[3] or "", "estado": (f[4] or "PENDIENTE").upper(),
                    "observaciones": f[5] or "", "asignado": f[6] or "", "inicio": _fecha(f[7]),
                    "fin": _fecha(f[8]), "criticidad": f[9] or "", "automatizado": f[10] or "No",
                    "pasos_ejecutados": f[11] or "", "resultado": f[12] or "", "evidencia": f[13] or ""})
    wb.close()
    return out


def leer_observaciones_dft(ruta: Path) -> list[dict]:
    wb = openpyxl.load_workbook(ruta, read_only=True)
    if "Observaciones DFT" not in wb.sheetnames:
        return []
    cols = ["n", "rf", "tipo", "referencia", "descripcion", "impacto", "pregunta", "estado", "historial"]
    out = [dict(zip(cols, f)) for f in wb["Observaciones DFT"].iter_rows(min_row=2, values_only=True) if f and f[0]]
    wb.close()
    return out


def _fecha(v):
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d")
    return v or ""


# ------------------------------------------------------------------ escritura (con respaldo y reintento)
def _respaldo(ruta: Path):
    hist = ruta.parent / "historial"
    hist.mkdir(exist_ok=True)
    shutil.copy2(ruta, hist / f"{ruta.stem}_{datetime.now():%Y%m%d_%H%M%S}{ruta.suffix}")


def _guardar(wb, ruta: Path):
    for intento in range(5):
        try:
            tmp = ruta.with_name(f"~tmp_{ruta.name}")
            wb.save(tmp)
            tmp.replace(ruta)
            return
        except PermissionError:
            time.sleep(1.5)
    raise ExcelAbierto(f"No se pudo guardar {ruta.name}: está abierto en otro programa.")


def modificar(ruta: Path, cambios: dict[str, dict], respaldo: bool = True):
    """cambios = {caso: {columna: valor, '+obs': 'texto ya con fecha'}}. Solo agrega a Observaciones."""
    if respaldo:
        _respaldo(ruta)
    wb = openpyxl.load_workbook(ruta)
    ws = wb["Hoja1"]
    idx = {c: i for i, c in enumerate(COLUMNAS)}
    for fila in ws.iter_rows(min_row=2):
        caso = fila[0].value
        if caso not in cambios:
            continue
        for col, valor in cambios[caso].items():
            if col == "+obs":
                previo = fila[idx["Observaciones"]].value
                fila[idx["Observaciones"]].value = f"{previo}\n{valor}" if previo else valor
            else:
                fila[idx[col]].value = valor
                if col == "Estado":
                    _pintar_estado(fila[idx[col]])
    _guardar(wb, ruta)


def observacion_dft(ruta: Path, n: int, estado: str, texto: str):
    _respaldo(ruta)
    wb = openpyxl.load_workbook(ruta)
    wo = wb["Observaciones DFT"]
    for fila in wo.iter_rows(min_row=2):
        if fila[0].value == n:
            fila[7].value = estado
            fila[8].value = f"{fila[8].value}\n{texto}" if fila[8].value else texto
    _guardar(wb, ruta)


def escribir_aprobacion(ruta: Path, analista: str, aprobado_por: str, nota: str):
    _respaldo(ruta)
    wb = openpyxl.load_workbook(ruta)
    ws = wb["Aprobación"] if "Aprobación" in wb.sheetnames else wb.create_sheet("Aprobación")
    if ws.max_row == 1 and ws["A1"].value is None:
        _cabecera(ws, ["Fecha", "Analista funcional", "Registrado por", "Nota"], [12, 30, 20, 80])
    ws.append([hoy(), analista, aprobado_por, nota])
    _guardar(wb, ruta)


def escribir_pasos(ruta: Path, filas: list[list], automatizado: dict[str, str]):
    _respaldo(ruta)
    wb = openpyxl.load_workbook(ruta)
    if "Pasos automatización" in wb.sheetnames:
        del wb["Pasos automatización"]
    wa = wb.create_sheet("Pasos automatización", index=1)
    _cabecera(wa, ["N°", "Tipo", "Frase del paso (plantilla)", "Ejemplo de uso", "Estado en la biblioteca",
                   "Casos que lo usan", "Cantidad de casos"], [5, 10, 60, 60, 24, 60, 10])
    for f in filas:
        wa.append(f)
    _formato_cuerpo(wa)
    ws = wb["Hoja1"]
    for fila in ws.iter_rows(min_row=2):
        if fila[0].value in automatizado:
            fila[10].value = automatizado[fila[0].value]
    _guardar(wb, ruta)
