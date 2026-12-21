"""Pairwise (all-pairs) por RF a partir de los factores del análisis."""
from allpairspy import AllPairs


def combinaciones(parametros: list[dict]) -> list[dict]:
    """[{nombre, valores}] -> [{nombre: valor, ...}] cubriendo todos los pares de valores."""
    ps = [p for p in parametros if p.get("valores")]
    if not ps:
        return []
    if len(ps) == 1:
        return [{ps[0]["nombre"]: v} for v in ps[0]["valores"]]
    nombres = [p["nombre"] for p in ps]
    return [dict(zip(nombres, fila)) for fila in AllPairs([p["valores"] for p in ps])]


def total_exhaustivo(parametros: list[dict]) -> int:
    n = 1
    for p in parametros:
        n *= max(1, len(p.get("valores") or []))
    return n
