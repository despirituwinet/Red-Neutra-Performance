"""Qué puede usar cada tipo de usuario. Para cambiar un acceso basta con editar ROLES o RUTAS."""
from __future__ import annotations

import re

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


def permite(rol: str, metodo: str, ruta: str) -> bool:
    propias = secciones(rol)
    return TODO in propias or any(metodo == m and re.fullmatch(patron, ruta)
                                  for s in propias for m, patron in RUTAS.get(s, []))
