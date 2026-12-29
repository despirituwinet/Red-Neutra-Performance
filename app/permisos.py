"""Qué puede usar cada tipo de usuario y qué proyectos ve. Para cambiar un acceso basta con editar ROLES o RUTAS."""
from __future__ import annotations

import json
import re

from app import estado, storage

TODO = "*"

# Tipo de usuario -> nombre visible y secciones que puede usar.
# Secciones: ia, documentos, proceso, testsuite, observaciones, automatizacion, usuarios.
ROLES = {
    "total": {"nombre": "Acceso total", "secciones": [TODO]},
    "procesos": {"nombre": "Procesos", "secciones": ["observaciones"]},
    "desarrollo": {"nombre": "Desarrollo", "secciones": ["observaciones"]},
}

# Peticiones que necesita cada sección. Lo que no figura aquí queda reservado al acceso total,
# así una ruta nueva nunca se abre por descuido.
_P = "/api/proyectos/[^/]+"
RUTAS = {
    "observaciones": [
        ("GET", "/api/config"),
        ("GET", "/api/proyectos"),
        ("GET", _P),
        ("GET", f"{_P}/(casos|observaciones)"),
        ("POST", f"{_P}/(observacion-dft|observacion-caso|testsuite|aprobar)"),
    ],
}


def secciones(rol: str) -> list[str]:
    return ROLES.get(rol, {}).get("secciones", [])


def acceso_total(rol: str) -> bool:
    return TODO in secciones(rol)


def permite(rol: str, metodo: str, ruta: str) -> bool:
    propias = secciones(rol)
    return TODO in propias or any(metodo == m and re.fullmatch(patron, ruta)
                                  for s in propias for m, patron in RUTAS.get(s, []))


# ------------------------------------------------------------------ proyectos
# Cada proyecto guarda en accesos.json los usuarios que pueden verlo. El acceso total los ve todos;
# para los demás, un proyecto sin su nombre en la lista no existe.
def _archivo(slug: str):
    return estado.WORKSPACE / slug / "accesos.json"


def usuarios_de(slug: str) -> list[str]:
    f = _archivo(slug)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def ve_proyecto(u: dict, slug: str) -> bool:
    if acceso_total(u["rol"]):
        return True
    estado._sync_inicio()
    return bool(re.fullmatch(r"[a-z0-9-]+", slug)) and u["usuario"] in usuarios_de(slug)


def ruta_de_proyecto(ruta: str) -> str:
    """Slug del proyecto al que apunta la petición, o vacío."""
    m = re.match(r"/api/proyectos/([^/]+)", ruta)
    return m[1] if m else ""


def dar_proyectos(usuario: str, elegidos: set[str]):
    """Deja al usuario con acceso solo a los proyectos elegidos."""
    for p in estado.Proyecto.todos():
        with estado.lock(p.slug):
            antes = usuarios_de(p.slug)
            despues = sorted(({*antes} - {usuario}) | ({usuario} if p.slug in elegidos else set()))
            if despues != sorted(antes):
                f = _archivo(p.slug)
                tmp = f.with_suffix(".tmp")
                tmp.write_text(json.dumps(despues, ensure_ascii=False), encoding="utf-8")
                tmp.replace(f)
                storage.sincronizar_archivo(f)
