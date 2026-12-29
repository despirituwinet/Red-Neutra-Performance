"""Testsuite en Excel con el formato oficial (Hoja1 de 15 columnas + hojas de apoyo).

Reglas: estados No ejecutado (inicial) / Passed / Failed / Blocked / Desestimado; columna K "Automatizado Si / No" solo Si/No;
columna L "Horas Estimadas" = 8 h / 20 casos por día. Las testsuites con un formato anterior (sin esa columna, con ella
en minutos o con los estados PASS / FAIL / PENDIENTE) se actualizan solas;
toda observación o cambio se agrega al campo Observaciones con su fecha (nunca se borra historial).
"""
from __future__ import annotations

import re
import shutil
import time
from copy import copy
from datetime import datetime
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from app import estado

COLUMNAS = ["Caso", "RF / CA / RN Asociado", "Escenario", "Pasos Gherkin", "Estado", "Observaciones",
            "Asignado", "Fecha inicio real", "Fecha fin real", "Criticidad", "Automatizado Si / No",
            "Horas Estimadas", "Pasos ejecutados", "Resultado real / causa", "Evidencia marcada"]
ANCHOS = [11, 16, 40, 60, 12, 50, 12, 13, 13, 10, 14, 11, 52, 60, 50]
TIEMPO = COLUMNAS.index("Horas Estimadas")         # posición desde 0 (columna L)
TITULO_MINUTOS = "Minutos Estimados"              # la columna L estuvo un tiempo en minutos: se convierte a horas
COLUMNAS_SIN_TIEMPO = COLUMNAS[:TIEMPO] + COLUMNAS[TIEMPO + 1:]   # formato anterior, que se sigue aceptando
ULTIMA = openpyxl.utils.get_column_letter(len(COLUMNAS))
HORAS_POR_CASO = 8 / 20                            # 20 casos por día de 8 horas
HORAS_ANTERIORES = (8 / 15, 8 / 17)                # valores que puso la app antes: se actualizan solos
MINUTOS_ANTERIORES = (480 / 17, 480 / 20)          # los mismos, cuando la columna estaba en minutos
ESTADOS = ("No ejecutado", "Passed", "Failed", "Blocked", "Desestimado")
INICIAL = ESTADOS[0]
DEL_ANALISTA = ("Blocked", "Desestimado")          # solo los pone y los quita el analista; la app no los cambia
# Escrituras que también se aceptan: las del formato anterior y las que usa el runner.
EQUIVALENTES = {e.lower(): e for e in ESTADOS} | {"pendiente": INICIAL, "pass": "Passed", "fail": "Failed",
                                                  "bloqueado": "Blocked"}
LISTA_ESTADOS = '"' + ",".join(ESTADOS) + '"'
VERDE = PatternFill("solid", fgColor="00463C")
CAB = Font(bold=True, color="FFFFFF")
CUERPO = Alignment(wrap_text=True, vertical="top")
FILL_ESTADO = {INICIAL: "FFF1C9", "Passed": "DFF3E8", "Failed": "FFE3DD", "Blocked": "FFD9A8", "Desestimado": "E3E6E5"}


class ExcelAbierto(RuntimeError):
    pass


def estado_actual(valor) -> str:
    """Estado con la escritura oficial. Vacío es No ejecutado; un valor desconocido queda igual."""
    texto = str(valor or "").strip()
    return EQUIVALENTES.get(texto.lower(), texto) or INICIAL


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
                   INICIAL, "\n".join(obs), "", None, None, c["criticidad"], "No", HORAS_POR_CASO, "", "", ""])
    _completar_tiempo(ws)
    _formato_cuerpo(ws)
    n = ws.max_row
    dv = DataValidation(type="list", formula1='"Si,No"', allow_blank=False, showErrorMessage=True,
                        errorTitle="Valor no permitido", error="Solo se permite Si o No")
    dv.add(f"K2:K{max(n, 2)}")
    ws.add_data_validation(dv)
    dv2 = DataValidation(type="list", formula1=LISTA_ESTADOS, allow_blank=False)
    dv2.add(f"E2:E{max(n, 2)}")
    ws.add_data_validation(dv2)
    if analistas:
        dv3 = DataValidation(type="list", formula1='"' + ",".join(analistas) + '"', allow_blank=True)
        dv3.add(f"G2:G{max(n, 2)}")
        ws.add_data_validation(dv3)
    ws.auto_filter.ref = f"A1:{ULTIMA}{n}"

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
    color = FILL_ESTADO.get(estado_actual(celda.value))
    if color:
        celda.fill = PatternFill("solid", fgColor=color)


# ------------------------------------------------------------------ columna Horas Estimadas
def _titulo_tiempo(cabecera) -> str:
    """Título de la columna L si es la del tiempo estimado (en horas o en minutos); vacío si no la tiene."""
    titulo = str(cabecera[TIEMPO] or "").strip().lower() if len(cabecera) > TIEMPO else ""
    return next((t for t in (COLUMNAS[TIEMPO], TITULO_MINUTOS) if t.lower() == titulo), "")


def _es_numero(valor) -> bool:
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def _es_alguno(valor, numeros) -> bool:
    return _es_numero(valor) and any(abs(valor - n) < 1e-9 for n in numeros)   # Excel redondea el último decimal


def _minutos_a_horas(ws):
    """Convierte la columna L de minutos a horas: lo que calculó la app se recalcula y lo escrito a mano se divide entre 60."""
    ws.cell(1, TIEMPO + 1).value = COLUMNAS[TIEMPO]
    for f in range(2, ws.max_row + 1):
        c = ws.cell(f, TIEMPO + 1)
        if _es_numero(c.value):
            c.value = HORAS_POR_CASO if _es_alguno(c.value, MINUTOS_ANTERIORES) else c.value / 60
            c.number_format = "0.00"
        elif isinstance(c.value, str) and c.value.startswith("="):
            c.value = f"=({c.value[1:]})/60"
            c.number_format = "0.00"


def _completar_tiempo(ws) -> bool:
    """Pone las horas a los casos sin valor o con uno que calculó la app antes. No cambia lo escrito a mano."""
    cambio = False
    for fila in ws.iter_rows(min_row=2, min_col=1, max_col=TIEMPO + 1):
        c = fila[TIEMPO]
        if fila[0].value and (c.value in (None, "") or _es_alguno(c.value, HORAS_ANTERIORES)):
            c.value = HORAS_POR_CASO
            cambio = True
        if _es_alguno(c.value, (HORAS_POR_CASO,)):
            c.number_format = "0.00"
    return cambio


def _correr_rangos(rangos) -> str:
    """Los rangos que están en la columna L o después pasan a la siguiente."""
    letra = openpyxl.utils.get_column_letter
    out = []
    for r in str(rangos).split():
        c1, f1, c2, f2 = openpyxl.utils.range_boundaries(r)
        c1, c2 = c1 + (c1 > TIEMPO), min(c2 + (c2 > TIEMPO), 16384)
        out.append(f"{letra(c1)}{f1}:{letra(c2)}{f2}")
    return " ".join(out)


def _insertar_tiempo(ws):
    """Inserta la columna L y corre las siguientes con su contenido, ancho, listas, formatos y enlaces."""
    anchos = {}
    for d in list(ws.column_dimensions.values()):
        for i in range(d.min or openpyxl.utils.column_index_from_string(d.index), (d.max or 0) + 1):
            anchos[i] = (d.width, d.hidden)
    combinadas = [str(r) for r in ws.merged_cells.ranges]
    for r in combinadas:
        ws.unmerge_cells(r)
    ws.insert_cols(TIEMPO + 1)
    for r in combinadas:
        ws.merge_cells(_correr_rangos(r))
    for fila in ws.iter_rows(min_col=TIEMPO + 2):
        for c in fila:
            if c.hyperlink:
                c.hyperlink.ref = c.coordinate
    for dv in ws.data_validations.dataValidation:
        dv.sqref = openpyxl.worksheet.cell_range.MultiCellRange(_correr_rangos(dv.sqref))
    formatos, ws.conditional_formatting = ws.conditional_formatting, type(ws.conditional_formatting)()
    for f in formatos:
        for regla in f.rules:
            ws.conditional_formatting.add(_correr_rangos(f.sqref), regla)
    if ws.auto_filter.ref:
        ws.auto_filter.ref = _correr_rangos(ws.auto_filter.ref)
        for f in ws.auto_filter.filterColumn:
            f.colId += f.colId >= TIEMPO
    if anchos:
        ws.column_dimensions.clear()
        for i, (ancho, oculta) in anchos.items():
            d = ws.column_dimensions[openpyxl.utils.get_column_letter(i + (i > TIEMPO))]
            d.width, d.hidden = ancho, oculta
    ws.column_dimensions[openpyxl.utils.get_column_letter(TIEMPO + 1)].width = ANCHOS[TIEMPO]
    cab, cuerpo = ws.cell(1, TIEMPO + 1, COLUMNAS[TIEMPO]), range(2, ws.max_row + 1)
    cab.fill, cab.font, cab.alignment = VERDE, CAB, Alignment(wrap_text=True, vertical="center")
    for f in cuerpo:
        c = ws.cell(f, TIEMPO + 1)
        c._style = copy(ws.cell(f, TIEMPO)._style)   # mismo aspecto que la columna K


# ------------------------------------------------------------------ analistas
ASIGNADO = COLUMNAS.index("Asignado")


def _actualizar_analistas(ws) -> bool:
    """Los nombres usados antes pasan al usuario actual, en los casos y en la lista desplegable."""
    usuarios = estado.nombres_anteriores()
    actual = lambda n: usuarios.get(str(n or "").strip().lower())
    cambio = False
    for (c,) in ws.iter_rows(min_row=2, min_col=ASIGNADO + 1, max_col=ASIGNADO + 1):
        if nuevo := actual(c.value):
            c.value, cambio = nuevo, True
    for dv in ws.data_validations.dataValidation:
        opciones = str(dv.formula1 or "").strip('"').split(",")
        if dv.type == "list" and str(dv.sqref).startswith("G") and any(map(actual, opciones)):
            dv.formula1 = '"' + ",".join(dict.fromkeys([*estado.analistas(), *(actual(o) or o for o in opciones)])) + '"'
            cambio = True
    return cambio


# ------------------------------------------------------------------ estados
def _actualizar_estados(ws) -> bool:
    """Pasa los estados del formato anterior (PASS / FAIL / PENDIENTE) a los actuales, en los casos y en la lista."""
    cambio = False
    for fila in ws.iter_rows(min_row=2, max_col=5):
        c = fila[4]
        if fila[0].value and c.value != (nuevo := estado_actual(c.value)):
            c.value, cambio = nuevo, True
            _pintar_estado(c)
    if ws.title != "Hoja1":
        return cambio
    listas = [dv for dv in ws.data_validations.dataValidation if dv.type == "list" and re.match(r"E\d", str(dv.sqref))]
    if not listas:
        dv = DataValidation(type="list", formula1=LISTA_ESTADOS, allow_blank=False)
        dv.add(f"E2:E{max(ws.max_row, 2)}")
        ws.add_data_validation(dv)
        return True
    for dv in listas:
        if dv.formula1 != LISTA_ESTADOS:
            dv.formula1, cambio = LISTA_ESTADOS, True
    return cambio


def _preparar(wb) -> bool:
    """Lleva un libro del formato anterior al actual. Devuelve si cambió algo."""
    cambio = False
    for nombre in ("Hoja1", RETIRADOS):
        if nombre not in wb.sheetnames:
            continue
        ws = wb[nombre]
        titulo = _titulo_tiempo([c.value for c in ws[1]])
        if not titulo:
            _insertar_tiempo(ws)
            cambio = True
        elif titulo == TITULO_MINUTOS:
            _minutos_a_horas(ws)
            cambio = True
        cambio |= _completar_tiempo(ws)
        cambio |= _actualizar_analistas(ws)
        cambio |= _actualizar_estados(ws)
    return cambio


def _abrir(ruta: Path):
    """Abre la testsuite para escribir, siempre con el formato actual (con respaldo si hubo que completarla)."""
    wb = openpyxl.load_workbook(ruta)
    if _preparar(wb):
        _respaldo(ruta)
    return wb


def completar(ruta: Path) -> bool:
    """Lleva una testsuite de un formato anterior al actual. Devuelve si el archivo cambió."""
    wb = openpyxl.load_workbook(ruta)
    if not _preparar(wb):
        return False
    _respaldo(ruta)
    _guardar(wb, ruta)
    return True


# ------------------------------------------------------------------ lectura
def validar(ruta: Path) -> list[str]:
    """Problemas de estructura de una testsuite subida (vacío = OK)."""
    try:
        wb = openpyxl.load_workbook(ruta)
    except Exception as e:
        return [f"No se pudo abrir el Excel: {e}"]
    if "Hoja1" not in wb.sheetnames:
        return ["Falta la hoja 'Hoja1' con los casos"]
    cab = [str(c.value or "").strip() for c in wb["Hoja1"][1]]
    titulo = _titulo_tiempo(cab)
    if titulo:   # vale en horas o en minutos (se convierte al guardarla)
        cab[TIEMPO] = COLUMNAS[TIEMPO]
    esperadas = COLUMNAS if titulo else COLUMNAS_SIN_TIEMPO
    cab = cab[:len(esperadas)]
    errores = [f"Columna {openpyxl.utils.get_column_letter(i+1)}: se esperaba '{e}' y dice '{r}'"
               for i, (e, r) in enumerate(zip(esperadas, cab + [""] * len(esperadas))) if e.lower() != r.lower()]
    for fila in wb["Hoja1"].iter_rows(min_row=2, values_only=True):
        if not fila[0]:
            continue
        if estado_actual(fila[4]) not in ESTADOS:
            errores.append(f"{fila[0]}: estado '{fila[4]}' no permitido ({' / '.join(ESTADOS)})")
        if fila[10] and str(fila[10]) not in ("Si", "No"):
            errores.append(f"{fila[0]}: Automatizado '{fila[10]}' no permitido (Si/No)")
    return errores[:20]


def leer_casos(ruta: Path) -> list[dict]:
    wb = openpyxl.load_workbook(ruta, read_only=True)
    out = []
    usuarios = estado.nombres_anteriores()
    filas = wb["Hoja1"].iter_rows(values_only=True)
    con_tiempo = bool(_titulo_tiempo(next(filas, ())))
    for f in filas:
        if not f or not f[0]:
            continue
        f = list(f) + [None] * (len(COLUMNAS) - len(f))
        if con_tiempo:   # así los índices valen para el formato nuevo y el anterior
            del f[TIEMPO]
        rf = re.match(r"CP(\d+)-", str(f[0]))
        out.append({"caso": f[0], "rf": f"RF-{rf.group(1)}" if rf else "", "referencias": f[1] or "",
                    "escenario": f[2] or "", "gherkin": f[3] or "", "estado": estado_actual(f[4]),
                    "observaciones": f[5] or "", "asignado": usuarios.get(str(f[6] or "").strip().lower(), f[6] or ""), "inicio": _fecha(f[7]),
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
    wb = _abrir(ruta)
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
    wb = _abrir(ruta)
    wo = wb["Observaciones DFT"]
    for fila in wo.iter_rows(min_row=2):
        if fila[0].value == n:
            fila[7].value = estado
            fila[8].value = f"{fila[8].value}\n{texto}" if fila[8].value else texto
    _guardar(wb, ruta)


def escribir_aprobacion(ruta: Path, analista: str, aprobado_por: str, nota: str):
    _respaldo(ruta)
    wb = _abrir(ruta)
    ws = wb["Aprobación"] if "Aprobación" in wb.sheetnames else wb.create_sheet("Aprobación")
    if ws.max_row == 1 and ws["A1"].value is None:
        _cabecera(ws, ["Fecha", "Analista funcional", "Registrado por", "Nota"], [12, 30, 20, 80])
    ws.append([hoy(), analista, aprobado_por, nota])
    _guardar(wb, ruta)


def escribir_pasos(ruta: Path, filas: list[list], automatizado: dict[str, str]):
    _respaldo(ruta)
    wb = _abrir(ruta)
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


# ------------------------------------------------------------------ versiones
RETIRADOS = "Casos retirados"


def ids_retirados(ruta: Path) -> list[str]:
    wb = openpyxl.load_workbook(ruta, read_only=True)
    ids = [f[0] for f in wb[RETIRADOS].iter_rows(min_row=2, values_only=True) if f and f[0]] if RETIRADOS in wb.sheetnames else []
    wb.close()
    return ids


def _agregar_obs(celda, linea: str):
    celda.value = f"{celda.value}\n{linea}" if celda.value else linea


def _ampliar_hoja1(ws):
    """Listas desplegables y filtro hasta la última fila."""
    n = max(ws.max_row, 2)
    for dv in ws.data_validations.dataValidation:
        col = re.match(r"[A-Z]+", str(dv.sqref))
        if col:
            dv.sqref = openpyxl.worksheet.cell_range.MultiCellRange(f"{col[0]}2:{col[0]}{n}")
    ws.auto_filter.ref = f"A1:{ULTIMA}{n}"


def aplicar_version(ruta: Path, n: int, res: dict, combos: dict, items: list[dict]):
    """Actualiza la testsuite a la versión n. Las filas de los casos sin cambios no se tocan."""
    _respaldo(ruta)
    wb = _abrir(ruta)
    ws = wb["Hoja1"]
    modificados = {c["id"]: c for c in res["modificados"]}
    retirar = {c["id"]: c for c in res["retirados"]}
    for f in ws.iter_rows(min_row=2, max_col=len(COLUMNAS)):
        caso = f[0].value
        if caso in retirar:
            _agregar_obs(f[5], linea_obs(f"Por retirar en la v{n}: {retirar[caso]['motivo']}", "Cambio de versión"))
        elif caso in modificados:
            c = modificados[caso]
            fin = _fecha(f[8].value)
            previo = estado_actual(f[4].value)
            _agregar_obs(f[5], linea_obs(f"Modificado en la v{n}: {c['motivo']}. Estado anterior: {previo}"
                                         + (f" ({fin})" if fin else ""), "Cambio de versión"))
            if c.get("observacion_dft"):
                _agregar_obs(f[5], linea_obs(c["observacion_dft"], "Observación DFT"))
            f[1].value, f[2].value = c["referencias"], c["escenario"]
            f[3].value = gherkin_texto(c["pasos"], c["resultado_esperado"])
            f[4].value = previo if previo in DEL_ANALISTA else INICIAL
            f[9].value, f[10].value = c["criticidad"], "No"
            for i in (7, 8, 12, 13, 14):   # fechas, pasos ejecutados, resultado y evidencia de la versión anterior
                f[i].value = None
            _pintar_estado(f[4])
    while ws.max_row > 1 and ws.cell(ws.max_row, 1).value is None:
        ws.delete_rows(ws.max_row)
    for c in res["nuevos"]:
        obs = [linea_obs(f"Nuevo en la v{n}: {c['motivo']}", "Cambio de versión")]
        if c.get("observacion_dft"):
            obs.append(linea_obs(c["observacion_dft"], "Observación DFT"))
        ws.append([c["id"], c["referencias"], c["escenario"], gherkin_texto(c["pasos"], c["resultado_esperado"]),
                   INICIAL, "\n".join(obs), "", None, None, c["criticidad"], "No", HORAS_POR_CASO, "", "", ""])
    _completar_tiempo(ws)
    _formato_cuerpo(ws)
    _ampliar_hoja1(ws)

    if "Observaciones DFT" in wb.sheetnames:   # se conservan las anteriores con su historial
        wo = wb["Observaciones DFT"]
    else:
        wo = wb.create_sheet("Observaciones DFT")
        _cabecera(wo, ["N°", "RF", "Tipo", "Referencia", "Descripción", "Impacto", "Pregunta al analista funcional",
                       "Estado", "Historial (con fecha)"], [5, 8, 18, 18, 60, 9, 50, 12, 50])
    ultimo = max([f[0] for f in wo.iter_rows(min_row=2, values_only=True) if isinstance(f[0], int)], default=0)
    for i, o in enumerate(res["analisis"]["observaciones"], start=ultimo + 1):
        wo.append([i, o["rf"], o["tipo"], o["referencia"], o["descripcion"], o["impacto"], o["pregunta"],
                   "Abierta", linea_obs(f"Registrada en el análisis de la v{n}")])
    _formato_cuerpo(wo)

    if combos and "Pairwise" in wb.sheetnames:
        wp = wb["Pairwise"]
        for i in range(wp.max_row, 1, -1):
            if wp.cell(i, 1).value in combos:
                wp.delete_rows(i)
        for rf, filas in combos.items():
            for i, f in enumerate(filas, start=1):
                wp.append([rf, i, "; ".join(f"{k} = {v}" for k, v in f.items())])
        _formato_cuerpo(wp)

    nombre = f"Cambios v{n}"
    if nombre in wb.sheetnames:
        del wb[nombre]
    wc = wb.create_sheet(nombre, index=1)
    _cabecera(wc, ["Caso", "Cambio", "Motivo", "Estado anterior"], [11, 14, 90, 16])
    textos = {"modificado": "Modificado", "nuevo": "Nuevo", "retirar": "Por retirar"}
    for i in items:
        wc.append([i["caso"], textos[i["tipo"]], i["motivo"], i["estado_anterior"]])
    _formato_cuerpo(wc)
    _resumen(wb, {r["rf"]: r["titulo"] for r in res["analisis"]["requerimientos"]}, n,
             res["analisis"]["proyecto"].get("version_dft", ""))
    _guardar(wb, ruta)


def _resumen(wb, titulos: dict, n: int, version_dft: str = ""):
    """Rehace la hoja Resumen con los casos vigentes de Hoja1."""
    anteriores, pie = {}, []
    if "Resumen" in wb.sheetnames:
        for f in wb["Resumen"].iter_rows(min_row=2, max_col=2, values_only=True):
            if re.match(r"RF", str(f[0] or "")):
                anteriores[f[0]] = f[1]
            elif f[0] == "Proyecto":
                pie.append([f[0], f[1]])
        del wb["Resumen"]
    titulos = anteriores | titulos
    filas = [f for f in wb["Hoja1"].iter_rows(min_row=2, max_col=len(COLUMNAS), values_only=True) if f[0]]
    num = lambda t: int(m.group()) if (m := re.search(r"\d+", str(t))) else 0
    por_rf: dict[int, list] = {}
    for f in filas:
        por_rf.setdefault(num(f[0]), []).append(f)
    nombres = {num(rf): (rf, t) for rf, t in titulos.items()}
    cuenta = lambda cs: [len(cs), sum("Observación DFT" in str(f[5] or "") for f in cs),
                         *(sum(f[9] == k for f in cs) for k in ("Alta", "Media", "Baja"))]
    wr = wb.create_sheet("Resumen")
    _cabecera(wr, ["RF", "Requerimiento", "Casos", "Casos con observación del DFT", "Alta", "Media", "Baja"],
              [9, 60, 8, 14, 8, 8, 8])
    for k in sorted({*por_rf, *nombres}):
        if k in por_rf:
            wr.append([*nombres.get(k, (f"RF-{k:02d}", "")), *cuenta(por_rf[k])])
    wr.append(["Total", None, *cuenta(filas)])
    wr.append([])
    for f in pie:
        wr.append(f)
    wr.append(["DFT", f"Versión {version_dft or n} · testsuite v{n} · actualizada {hoy()}"])
    _formato_cuerpo(wr)


def decidir_retiro(ruta: Path, caso: str, retirar: bool, n: int, motivo: str, analista: str):
    """Retirar pasa la fila completa a 'Casos retirados'; mantener la deja con la decisión anotada."""
    wb = _abrir(ruta)
    ws = wb["Hoja1"]
    fila = next((f for f in ws.iter_rows(min_row=2, max_col=len(COLUMNAS)) if f[0].value == caso), None)
    if fila is None:
        if retirar:   # ya se quitó al subir una testsuite revisada
            return
        raise ValueError(f"{caso} ya no está en la testsuite: no se puede mantener")
    _respaldo(ruta)
    if not retirar:
        _agregar_obs(fila[5], linea_obs(f"Se mantiene en la v{n} ({analista})", "Cambio de versión"))
    else:
        if RETIRADOS not in wb.sheetnames:
            _cabecera(wb.create_sheet(RETIRADOS), COLUMNAS + ["Versión", "Fecha de retiro", "Retirado por", "Motivo"],
                      ANCHOS + [9, 14, 16, 60])
        wr = wb[RETIRADOS]
        wr.append([c.value for c in fila] + [f"v{n}", hoy(), analista, motivo])
        _formato_cuerpo(wr)
        ws.delete_rows(fila[0].row)
        _ampliar_hoja1(ws)
        _resumen(wb, {}, n)
    _guardar(wb, ruta)
