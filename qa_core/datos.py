"""Datos de prueba (.yaml en casos/datos/) y consultas SQL (.sql en casos/sql/)."""
import os
import re
from pathlib import Path

import yaml

SOLO_LECTURA = re.compile(r"^\s*(select|with|show|describe|desc|explain)\b", re.I)


def cargar_dato(proyecto_dir: Path, nombre: str) -> dict:
    ruta = proyecto_dir / "casos" / "datos" / f"{nombre}.yaml"
    if not ruta.exists():
        raise AssertionError(f"No existe el dato de prueba {ruta.name} en casos/datos/")
    data = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    campos = data.get("campos", data)
    if not isinstance(campos, dict) or not campos:
        raise AssertionError(f"{ruta.name} no tiene campos definidos (completar antes de ejecutar)")
    pend = [k for k, v in campos.items() if v in (None, "", "POR_DEFINIR")]
    if pend:
        raise AssertionError(f"{ruta.name}: faltan valores para {', '.join(pend)}")
    return campos


def cargar_dato_completo(proyecto_dir: Path, nombre: str) -> dict:
    """Dato con identificador (texto que ubica el registro en la grilla) y consulta opcional:
    identificador: "B00024"
    consulta: RF20_existe_b00024     # opcional, verifica en BD que el registro existe
    campos: {...}                    # opcional
    """
    ruta = proyecto_dir / "casos" / "datos" / f"{nombre}.yaml"
    if not ruta.exists():
        raise AssertionError(f"No existe el dato de prueba {ruta.name} en casos/datos/")
    data = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    ident = str(data.get("identificador") or "").strip()
    if not ident or ident == "POR_DEFINIR":
        raise AssertionError(f"{ruta.name}: falta 'identificador' (texto que ubica el registro en la grilla)")
    data["campos"] = data.get("campos") or {}
    pend = [k for k, v in data["campos"].items() if v == "POR_DEFINIR"]
    if pend:
        raise AssertionError(f"{ruta.name}: faltan valores para {', '.join(pend)}")
    return data


class Consulta:
    """Archivo .sql con cabecera opcional:
    -- esquema: opticore_RM
    -- esperado: >=1        (filas o total; también ==N, 0)
    -- mock: 12324          (valor usado en modo demo, sin BD)
    """

    def __init__(self, proyecto_dir: Path, nombre: str):
        self.nombre = nombre
        self.ruta = proyecto_dir / "casos" / "sql" / f"{nombre}.sql"
        if not self.ruta.exists():
            raise AssertionError(f"No existe la consulta {self.ruta.name} en casos/sql/")
        texto = self.ruta.read_text(encoding="utf-8")
        meta = dict(re.findall(r"^--[ \t]*(\w+)[ \t]*:[ \t]*(.*?)[ \t]*$", texto, re.M))
        self.esquema = meta.get("esquema", "")
        self.esperado = meta.get("esperado", ">=1")
        self.mock = meta.get("mock") or None
        cuerpo = "\n".join(l for l in texto.splitlines() if not l.strip().startswith("--"))
        self.sentencias = [s.strip() for s in cuerpo.split(";") if s.strip()]
        if not self.sentencias or "POR_DEFINIR" in cuerpo:
            raise AssertionError(f"{self.ruta.name} no tiene SQL definido (completar antes de ejecutar)")
        malas = [s for s in self.sentencias if not SOLO_LECTURA.match(s)]
        if malas:
            raise AssertionError(f"{self.ruta.name}: solo se permiten consultas de lectura (SELECT)")

    def ejecutar(self, es_mock: bool) -> tuple[list, int]:
        """Devuelve (filas de la última sentencia, total = suma de la 1a columna si son conteos)."""
        if es_mock:
            if self.mock is None:
                raise AssertionError(f"Modo demo: {self.ruta.name} no tiene '-- mock:' definido")
            n = int(self.mock)
            return [(n,)], n
        import pymysql
        con = pymysql.connect(host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "3306")),
                              user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
                              database=self.esquema or None, read_timeout=120)
        try:
            with con.cursor() as cur:
                total, filas = 0, []
                for s in self.sentencias:
                    cur.execute(s)
                    filas = list(cur.fetchall())
                    if len(filas) == 1 and len(filas[0]) == 1 and isinstance(filas[0][0], int):
                        total += filas[0][0]
                    else:
                        total += len(filas)
                return filas, total
        finally:
            con.close()

    def cumple(self, total: int) -> bool:
        m = re.match(r"(>=|<=|==|>|<)?\s*(\d+)", self.esperado.strip())
        if not m:
            return total >= 1
        op, n = m.group(1) or "==", int(m.group(2))
        return {">=": total >= n, "<=": total <= n, "==": total == n, ">": total > n, "<": total < n}[op]
