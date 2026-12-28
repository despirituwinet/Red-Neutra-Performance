"""Proceso DFT -> testsuite (pasos 0 a 5 del flujo), en segundo plano y con progreso."""
from __future__ import annotations

import json
import re
import shutil
import threading
import traceback
from datetime import datetime
from pathlib import Path

from app import anexos, automatizacion, dft, ia, ia_config, pairwise, storage, testsuite, versiones
from app.estado import Proyecto, analistas

ETAPAS = ["Crear carpetas", "Guardar DFT", "Convertir a .md", "Analizar observaciones",
          "Pairwise", "Generar casos", "Crear testsuite"]
PROGRESO: dict[str, dict] = {}


def progreso(slug: str) -> dict:
    return PROGRESO.get(slug) or {"estado": "sin_proceso", "etapa": -1, "etapas": ETAPAS, "log": []}


class _Prog:
    def __init__(self, p: Proyecto):
        self.p = p
        self.d = PROGRESO[p.slug] = {"estado": "corriendo", "etapa": 0, "etapas": ETAPAS, "log": [],
                                     "error": "", "inicio": datetime.now().isoformat(timespec="seconds")}

    def log(self, msg: str):
        linea = f"{datetime.now():%H:%M:%S} {msg}"
        self.d["log"].append(linea)
        log_path = self.p.dir / "Observaciones" / "proceso.log"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
        storage.sincronizar_archivo(log_path)

    def etapa(self, i: int, msg: str | None = None):
        self.d["etapa"] = i
        self.log(msg or ETAPAS[i])


def iniciar(p: Proyecto, archivo: Path):
    threading.Thread(target=_procesar, args=(p, archivo), daemon=True).start()


def generar_paquete(p: Proyecto, md: str):
    """Paquete del modo manual: DFT y anexos; en una versión nueva, también la testsuite actual y las diferencias."""
    cat = [c["patron"] for c in automatizacion.catalogo()]
    extra = (anexos.bloque(p), anexos.para_adjuntar(p))
    if versiones.comparando(p):
        texto = ia.paquete_version(md, cat, versiones.suite_texto(p), versiones.diferencias(p, md),
                                   versiones.numero(p) + 1, *extra)
    else:
        texto = ia.paquete_manual(md, cat, *extra)
    paquete = p.dir / "Observaciones" / "paquete_analisis_IA.md"
    paquete.write_text(texto, encoding="utf-8")
    storage.sincronizar_archivo(paquete)


def cambiar_documentos(p: Proyecto, dft_nuevo: tuple[str, bytes] | None, agregar: list[tuple[str, bytes]],
                       quitar: list[str], analista: str, motor: str):
    """Nueva versión (si ya hay testsuite) o corrección de los documentos de un análisis sin terminar."""
    if p.testsuite and not versiones.comparando(p):
        versiones.abrir(p, analista)
    doc = p.dir / "Documento"
    if dft_nuevo:
        for nombre in {p.data.get("dft"), p.data.get("md")} - {"", None}:
            (doc / nombre).unlink(missing_ok=True)
        shutil.rmtree(doc / "media", ignore_errors=True)
        nombre, datos = dft_nuevo
        (doc / nombre).write_bytes(datos)
        storage.sincronizar_archivo(doc / nombre)
        p.data["dft"] = nombre
    for aid in quitar:
        anexos.quitar(p, aid)
    for nombre, datos in agregar:
        anexos.guardar(p, nombre, datos, analista)
    p.data.update(etapa="procesando", motor=motor)
    p.guardar()
    iniciar(p, doc / p.data["dft"])


def cancelar_version(p: Proyecto):
    versiones.cancelar(p)
    PROGRESO.pop(p.slug, None)


def _procesar(p: Proyecto, archivo: Path):
    pr = _Prog(p)
    try:
        pr.etapa(0, "Carpetas Documento, Evidencias, Observaciones y TestSuit listas")
        pr.etapa(1, f"DFT guardado en Documento/{archivo.name}")
        pr.etapa(2, "Convirtiendo a Markdown…")
        md_path = dft.a_markdown(archivo, p.dir / "Documento")
        md = md_path.read_text(encoding="utf-8")
        p.data["md"] = md_path.name
        p.guardar()
        storage.sincronizar_archivo(md_path)
        pr.log(f"Markdown generado: {md_path.name} ({len(md):,} caracteres)")
        anexos.leer_pendientes(p, pr.log)

        cfg_ia = ia_config.cargar()
        ok, motivo = ia.disponible(cfg_ia)
        if p.data.get("motor") in ("manual", "claude_code"):  # elegido por el usuario: no llama a la API aunque haya clave
            ok, motivo = False, "Análisis sin API: no se usa la API Key."
        if not ok:
            generar_paquete(p, md)
            p.data.update(etapa="esperando_manual", ia_modo="manual")
            p.guardar()
            pr.log(motivo)
            pr.log("Descarga el paquete, procésalo con la IA que prefieras y sube el JSON resultante.")
            pr.d["estado"] = "manual"
            return

        p.data["ia_modo"] = "api"
        nombre_ia = ia_config.PROVEEDORES[cfg_ia["proveedor"]]["nombre"]
        pr.etapa(3, f"Analizando el DFT con {nombre_ia} · {cfg_ia['modelo']}…")
        txt_anexos = anexos.bloque(p)
        if txt_anexos:
            pr.log(f"Se incluyen {len(anexos.lista(p))} documentos adicionales ({len(txt_anexos):,} caracteres)")
        if versiones.comparando(p):
            _finalizar_version(p, pr, _comparar(p, pr, md, cfg_ia, txt_anexos))
            return
        analisis = ia.analizar(md, pr.log, cfg=cfg_ia, anexos=txt_anexos)
        pr.log(f"{len(analisis['requerimientos'])} RF · {len(analisis['observaciones'])} observaciones del DFT")

        pr.etapa(4, "Calculando combinaciones Pairwise por RF…")
        combos = _combos(analisis, pr.log)

        pr.etapa(5, "Generando casos de prueba (verbo Validar, Gherkin en español)…")
        cat = [c["patron"] for c in automatizacion.catalogo()]
        casos = []
        for req in analisis["requerimientos"]:
            obs = [o for o in analisis["observaciones"] if o["rf"] == req["rf"]]
            cs = ia.generar_casos(md, req, combos.get(req["rf"], []), obs, cat, pr.log, cfg=cfg_ia, anexos=txt_anexos)
            for c in cs:
                c["rf"] = req["rf"]
            casos += cs
            pr.log(f"{req['rf']}: {len(cs)} casos")
        _finalizar(p, pr, analisis, casos, combos)
    except Exception as e:  # noqa: BLE001
        pr.d.update(estado="error", error=str(e))
        pr.log(f"ERROR: {e}")
        log_path = p.dir / "Observaciones" / "proceso.log"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        storage.sincronizar_archivo(log_path)
        p.data["etapa"] = "error"
        p.guardar()


def _comparar(p: Proyecto, pr: _Prog, md: str, cfg_ia: dict, txt_anexos: str) -> dict:
    """Con la API: primero qué casos cambian y luego sus pasos, RF por RF."""
    pr.log(f"Comparando con la testsuite de la v{versiones.numero(p)}…")
    res = ia.comparar(md, versiones.suite_texto(p), versiones.diferencias(p, md), pr.log, cfg=cfg_ia, anexos=txt_anexos)
    pr.log(f"{len(res['modificados'])} casos por modificar · {len(res['nuevos'])} nuevos · {len(res['retirados'])} por retirar")
    por_rf: dict[int, dict] = {}
    for tipo in ("modificados", "nuevos"):
        for c in res[tipo]:
            n = _num_rf(c["rf"] if tipo == "nuevos" else c["id"])
            por_rf.setdefault(n, {"modificados": [], "nuevos": []})[tipo].append(c)
    reqs = {_num_rf(r["rf"]): r for r in res["analisis"]["requerimientos"]}
    cat = [c["patron"] for c in automatizacion.catalogo()]
    pr.etapa(5, "Escribiendo los casos modificados y nuevos…")
    listos = {"modificados": [], "nuevos": []}
    for n, pedido in sorted(por_rf.items()):
        rf = f"RF-{n:02d}"
        req = reqs.get(n) or {"rf": rf, "titulo": "", "criterios": [], "reglas": []}
        cs = ia.generar_cambios(md, req, versiones.suite_texto(p, rf), pedido["modificados"], pedido["nuevos"], cat,
                                pr.log, cfg=cfg_ia, anexos=txt_anexos)
        ids = {m["id"] for m in pedido["modificados"]}
        hechos = [c for c in cs["modificados"] if c["id"] in ids]
        faltan = ids - {c["id"] for c in hechos}
        if faltan or len(cs["nuevos"]) < len(pedido["nuevos"]):
            raise ia.IAError(f"{rf}: la IA no devolvió todos los casos pedidos"
                             + (f" ({', '.join(sorted(faltan))})" if faltan else "") + ". Vuelve a intentarlo.")
        listos["modificados"] += hechos
        listos["nuevos"] += [c | {"rf": req["rf"]} for c in cs["nuevos"]]
        pr.log(f"{rf}: {len(hechos)} modificados, {len(cs['nuevos'])} nuevos")
    return res | listos


def _finalizar_version(p: Proyecto, pr: _Prog, res: dict):
    errores = versiones.revisar(p, res)
    if errores:
        raise ValueError("; ".join(errores[:10]))
    pr.etapa(4, "Calculando combinaciones Pairwise de los RF que cambian…")
    combos = _combos(res["analisis"], pr.log)
    n = versiones.numero(p) + 1
    pr.etapa(6, f"Actualizando la testsuite a la v{n}…")
    cambios = versiones.aplicar(p, res, combos)
    if res["analisis"]["observaciones"]:
        _informe_observaciones(p, res["analisis"])
    cuenta = {t: sum(i["tipo"] == t for i in cambios["items"]) for t in ("modificado", "nuevo", "retirar")}
    pr.log(f"Testsuite v{n} lista: {cambios['sin_cambios']} sin cambios · {cuenta['modificado']} modificados · "
           f"{cuenta['nuevo']} nuevos · {cuenta['retirar']} por retirar")
    pr.d.update(estado="ok", etapa=len(ETAPAS))


def importar_manual(p: Proyecto, data: dict):
    """JSON del modo manual: {analisis, casos[]}, o los cambios de una versión (prompts.ESQUEMA_VERSION)."""
    if versiones.comparando(p):
        pr = _Prog(p)
        pr.d["etapa"] = 3
        pr.log("Comparación importada (modo manual)")
        try:
            _finalizar_version(p, pr, data)
        except Exception as e:
            pr.log(f"No se pudo importar: {e}")
            pr.d["estado"] = "manual"
            raise
        return
    if "analisis" not in data or "casos" not in data:
        raise ValueError("El JSON debe tener las claves 'analisis' y 'casos'")
    pr = _Prog(p)
    pr.d["etapa"] = 3
    pr.log("Análisis importado (modo manual)")
    try:
        analisis = data["analisis"]
        pr.etapa(4, "Calculando combinaciones Pairwise por RF…")
        combos = _combos(analisis, pr.log)
        pr.etapa(5, f"{len(data['casos'])} casos importados")
        _finalizar(p, pr, analisis, data["casos"], combos)
    except Exception as e:
        pr.log(f"No se pudo importar: {e}")
        pr.d["estado"] = "manual"   # sigue esperando un JSON correcto
        raise


def _combos(analisis: dict, log) -> dict[str, list[dict]]:
    combos = {}
    for f in analisis["factores"]:
        filas = pairwise.combinaciones(f["parametros"])
        combos[f["rf"]] = filas
        log(f"{f['rf']}: {len(filas)} combinaciones Pairwise (de {pairwise.total_exhaustivo(f['parametros'])} posibles)")
    return combos


def _num_rf(rf: str) -> int:
    m = re.search(r"\d+", rf)
    return int(m.group()) if m else 0


def _finalizar(p: Proyecto, pr: _Prog, analisis: dict, casos: list[dict], combos: dict):
    # verbo Validar + IDs CP<rf>-<correlativo global> ordenados por RF
    casos.sort(key=lambda c: _num_rf(c["rf"]))
    for i, c in enumerate(casos, start=1):
        esc = c["escenario"].strip()
        if not esc.lower().startswith("validar"):
            esc = "Validar " + esc[:1].lower() + esc[1:]
        c["escenario"] = esc
        c["id"] = f"CP{_num_rf(c['rf']):02d}-{i:02d}"
    proyecto = analisis["proyecto"]
    p.data["codigo"] = proyecto.get("codigo") or p.data.get("codigo", "")
    p.analisis_json.write_text(json.dumps({"analisis": analisis, "casos": casos, "combos": combos},
                                          ensure_ascii=False, indent=1), encoding="utf-8")
    storage.sincronizar_archivo(p.analisis_json)
    _informe_observaciones(p, analisis)

    pr.etapa(6, "Creando la testsuite en Excel…")
    codigo = p.data["codigo"] or p.slug.upper()
    nombre = f"TESTSUIT-{codigo}{' - ' + proyecto['bloque'] if proyecto.get('bloque') else ''}.xlsx"
    nombre = re.sub(r'[\\/:*?"<>|]', "-", nombre)
    destino = p.dir / "TestSuit" / nombre
    testsuite.crear(destino, proyecto, analisis, casos, combos, analistas())
    p.data.update(testsuite=nombre, etapa="generado", aprobacion=None)
    p.guardar()
    storage.sincronizar_archivo(destino)
    pr.log(f"Testsuite lista: {nombre} · {len(casos)} casos · {len(analisis['observaciones'])} observaciones")
    pr.d.update(estado="ok", etapa=len(ETAPAS))


def _informe_observaciones(p: Proyecto, analisis: dict):
    hoy = datetime.now().strftime("%d/%m/%Y")
    lineas = [f"# Observaciones del DFT · {analisis['proyecto'].get('codigo', '')}", "",
              f"Fecha: {hoy}. Revisar con el analista funcional antes de aprobar la testsuite.", ""]
    for tipo in ("Inconsistencia", "Incongruencia", "Información incompleta"):
        obs = [o for o in analisis["observaciones"] if o["tipo"] == tipo]
        if not obs:
            continue
        lineas += [f"## {tipo} ({len(obs)})", ""]
        for o in obs:
            lineas += [f"- **{o['rf']} · {o['referencia']}** ({o['impacto']}): {o['descripcion']}",
                       f"  - Pregunta: {o['pregunta']}"]
        lineas.append("")
    f = p.dir / "Observaciones" / f"observaciones_DFT_{datetime.now():%Y%m%d}.md"
    f.write_text("\n".join(lineas), encoding="utf-8")
    storage.sincronizar_archivo(f)