"""Editor web de datos de prueba (.yaml) y consultas (.sql) con valores POR_DEFINIR (paso 5)."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from app.estado import Proyecto

NOMBRE_RX = re.compile(r"^[\w.-]{1,80}$")
SOLO_LECTURA = re.compile(r"^\s*(select|with|show|describe|desc|explain)\b", re.I)
PROHIBIDAS = re.compile(r"\b(insert|update|delete|drop|alter|create|truncate|replace|grant|revoke|call|load|into\s+outfile)\b", re.I)


def _ruta(p: Proyecto, tipo: str, nombre: str) -> Path:
    if not NOMBRE_RX.match(nombre):
        raise ValueError("Nombre no válido")
    return p.dir / "casos" / ("datos" if tipo == "dato" else "sql") / f"{nombre}.{'yaml' if tipo == 'dato' else 'sql'}"


def leer_dato(p: Proyecto, nombre: str) -> dict:
    f = _ruta(p, "dato", nombre)
    data = yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else {}
    data = data or {}
    campos = data.get("campos", {}) if isinstance(data.get("campos", {}), dict) else {}
    return {"nombre": nombre, "identificador": str(data.get("identificador") or ""),
            "consulta": str(data.get("consulta") or ""), "campos": {str(k): ("" if v is None else str(v)) for k, v in campos.items()}}


def pendiente_dato(d: dict) -> bool:
    return (not d["campos"] and not d["identificador"]) or any(
        v in ("", "POR_DEFINIR") for v in d["campos"].values()) or d["identificador"] == "POR_DEFINIR"


def leer_consulta(p: Proyecto, nombre: str) -> dict:
    f = _ruta(p, "consulta", nombre)
    texto = f.read_text(encoding="utf-8") if f.exists() else ""
    meta = dict(re.findall(r"^--[ \t]*(\w+)[ \t]*:[ \t]*(.*?)[ \t]*$", texto, re.M))
    sql = "\n".join(l for l in texto.splitlines() if not l.strip().startswith("--")).strip()
    return {"nombre": nombre, "esquema": meta.get("esquema", ""), "esperado": meta.get("esperado", ">=1"),
            "mock": meta.get("mock", ""), "sql": sql}


def pendiente_consulta(q: dict) -> bool:
    return not q["sql"] or "POR_DEFINIR" in q["sql"] or q["esquema"] in ("", "POR_DEFINIR")


def guardar_dato(p: Proyecto, nombre: str, identificador: str, consulta: str, campos: dict, autor: str):
    if consulta and not NOMBRE_RX.match(consulta):
        raise ValueError("Nombre de consulta no válido")
    limpio = {str(k).strip(): str(v).strip() for k, v in campos.items() if str(k).strip()}
    doc = {"campos": limpio}
    if identificador.strip():
        doc = {"identificador": identificador.strip(), **({"consulta": consulta} if consulta else {}), **doc}
    _ruta(p, "dato", nombre).write_text(
        f"# Dato de prueba · editado en la web por {autor}\n"
        "# identificador = texto que ubica el registro en la grilla; campos = etiqueta en pantalla: valor\n"
        + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")


def guardar_consulta(p: Proyecto, nombre: str, esquema: str, esperado: str, mock: str, sql: str, autor: str):
    sentencias = [x.strip() for x in sql.strip().rstrip(";").split(";") if x.strip()]
    if not sentencias:
        raise ValueError("Escribe la consulta SQL")
    for x in sentencias:
        if not SOLO_LECTURA.match(x) or PROHIBIDAS.search(x):
            raise ValueError("Solo se permiten consultas de lectura (SELECT)")
    if not re.fullmatch(r"(>=|<=|==|>|<)?\s*\d+", esperado.strip() or ">=1"):
        raise ValueError("Resultado esperado no válido: usa >=1, ==0, ==N…")
    if mock.strip() and not mock.strip().isdigit():
        raise ValueError("El valor de demo debe ser un número")
    if not esquema.strip():
        raise ValueError("Indica el esquema de base de datos")
    _ruta(p, "consulta", nombre).write_text(
        f"-- Consulta de solo lectura · editada en la web por {autor}\n-- esquema: {esquema.strip()}\n"
        f"-- esperado: {esperado.strip() or '>=1'}\n-- mock: {mock.strip()}\n" + ";\n".join(sentencias) + ";\n",
        encoding="utf-8")


def resumen(p: Proyecto) -> dict:
    uso = (p.data.get("automatizacion") or {}).get("uso", {"datos": {}, "consultas": {}})
    datos = []
    for n, casos in sorted(uso.get("datos", {}).items()):
        d = leer_dato(p, n)
        datos.append(d | {"casos": casos, "pendiente": pendiente_dato(d)})
    consultas = []
    for n, casos in sorted(uso.get("consultas", {}).items()):
        q = leer_consulta(p, n)
        consultas.append(q | {"casos": casos, "pendiente": pendiente_consulta(q)})
    return {"datos": datos, "consultas": consultas}


def casos_con_pendientes(p: Proyecto) -> dict[str, list[str]]:
    r = resumen(p)
    out: dict[str, list[str]] = {}
    for item in r["datos"] + r["consultas"]:
        if item["pendiente"]:
            for c in item["casos"]:
                out.setdefault(c, []).append(item["nombre"])
    return out
