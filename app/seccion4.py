"""Sección 4: revisar observaciones y aprobar la testsuite.

Pantalla: static/seccion4.html, seccion4.js y seccion4.css. Accesos: permisos.py.
El nombre de quien registra sale siempre de la sesión.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from app import automatizacion, storage, testsuite, versiones
from app.acceso import usuario_actual
from app.comun import buscar, guardar_subida, requiere
from app.estado import hoy, lock

rutas = APIRouter()


@rutas.get("/api/proyectos/{slug}/observaciones")
def observaciones(slug: str):
    p = buscar(slug)
    return testsuite.leer_observaciones_dft(p.testsuite) if p.testsuite else []


class ObsCaso(BaseModel):
    caso: str
    texto: str
    tipo: str = "Observación"


@rutas.post("/api/proyectos/{slug}/observacion-caso")
def observacion_caso(slug: str, o: ObsCaso, u: dict = Depends(usuario_actual)):
    p = buscar(slug)
    if not o.texto.strip():
        raise HTTPException(400, "Escribe la observación")
    linea = testsuite.linea_obs(f"{o.texto.strip()} ({u['nombre']})", o.tipo)
    with lock(slug):
        try:
            testsuite.modificar(p.testsuite, {o.caso: {"+obs": linea}})
            storage.sincronizar_archivo(p.testsuite)
        except testsuite.ExcelAbierto as e:
            raise HTTPException(423, str(e))
    return {"ok": True, "linea": linea}


class ObsDft(BaseModel):
    n: int
    estado: str
    texto: str


@rutas.post("/api/proyectos/{slug}/observacion-dft")
def observacion_dft(slug: str, o: ObsDft, u: dict = Depends(usuario_actual)):
    p = buscar(slug)
    with lock(slug):
        antes = next((x["estado"] or "Abierta" for x in testsuite.leer_observaciones_dft(p.testsuite) if x["n"] == o.n), "Abierta")
        tipo = "Seguimiento" if o.estado == antes else "Levantada" if o.estado == "Levantada" else "Reabierta"
        linea = testsuite.linea_obs(f"{o.texto.strip()} ({u['nombre']})", tipo)
        testsuite.observacion_dft(p.testsuite, o.n, o.estado, linea)
        storage.sincronizar_archivo(p.testsuite)
    return {"ok": True, "linea": linea}


@rutas.post("/api/proyectos/{slug}/testsuite")
async def subir_revisada(slug: str, archivo: UploadFile = File(...), u: dict = Depends(usuario_actual)):
    """El analista sube la testsuite revisada en Excel: se valida y se guarda con respaldo."""
    p = buscar(slug)
    tmp = p.dir / "TestSuit" / "~subida.xlsx"
    await guardar_subida(archivo, tmp)
    errores = testsuite.validar(tmp)
    if errores:
        tmp.unlink(missing_ok=True)
        raise HTTPException(422, "; ".join(errores))
    with lock(slug):
        testsuite._respaldo(p.testsuite)
        tmp.replace(p.testsuite)
        testsuite.escribir_aprobacion(p.testsuite, "-", u["nombre"], "Testsuite revisada subida a la app")
        storage.sincronizar_archivo(p.testsuite)
        if p.data["etapa"] in ("aprobado", "automatizado"):
            p.data.update(etapa="generado", aprobacion=None)
            p.guardar()
    return p.resumen()


class Aprobacion(BaseModel):
    analista_funcional: str
    nota: str = ""
    acepta_abiertas: bool = False


@rutas.post("/api/proyectos/{slug}/aprobar")
def aprobar(slug: str, a: Aprobacion, u: dict = Depends(usuario_actual)):
    p = buscar(slug)
    requiere(p, "generado", "aprobado", "automatizado")
    abiertas = [o for o in testsuite.leer_observaciones_dft(p.testsuite) if (o.get("estado") or "Abierta") == "Abierta"]
    if abiertas and not a.acepta_abiertas:
        raise HTTPException(409, f"Hay {len(abiertas)} observaciones del DFT abiertas: confírmalo para aprobar")
    por_decidir = versiones.por_decidir(p)
    if por_decidir:
        raise HTTPException(409, f"Decide en la sección 3 si se retiran o se mantienen: {', '.join(por_decidir[:10])}")
    if not a.analista_funcional.strip():
        raise HTTPException(400, "Indica el analista funcional que aprueba")
    nota = a.nota or (f"Aprobada con {len(abiertas)} observaciones abiertas" if abiertas else "Aprobada")
    with lock(slug):
        testsuite.escribir_aprobacion(p.testsuite, a.analista_funcional, u["nombre"], nota)
        storage.sincronizar_archivo(p.testsuite)
        automatizado = p.data["etapa"] == "automatizado"   # los casos no cambiaron: se conserva lo generado
        p.data.update(etapa="automatizado" if automatizado else "aprobado",
                      aprobacion={"analista_funcional": a.analista_funcional,
                                  "registrado_por": u["nombre"], "fecha": hoy(), "nota": nota})
        p.guardar()
        aviso = ""
        if not automatizado:
            try:
                automatizacion.aplicar(p)      # aprobar deja los casos listos para ejecutar
            except Exception as e:             # la aprobación ya quedó registrada
                print(f"[aprobar] {slug}: no se generó la automatización: {type(e).__name__}: {e}", flush=True)
                aviso = "Aprobada, pero no se pudo preparar la ejecución. Usa «Generar automatización» en el paso 5."
    return p.resumen() | {"aviso": aviso}
