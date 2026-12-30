"""Adaptador local de los datos YAML y consultas del runner TypeScript."""

import json
import os
import re
import sys
from pathlib import Path

from qa_core import datos


def main():
    tipo, nombre = sys.argv[1:]
    if not re.fullmatch(r"[\w.-]{1,80}", nombre) or nombre in (".", ".."):
        raise ValueError("Nombre de dato o consulta inválido.")
    proyecto = Path(os.environ["QA_PROYECTO_DIR"])
    if tipo == "dato":
        resultado = datos.cargar_dato(proyecto, nombre)
    elif tipo == "registro":
        resultado = datos.cargar_dato_completo(proyecto, nombre)
    elif tipo == "consulta":
        consulta = datos.Consulta(proyecto, nombre)
        _, total = consulta.ejecutar(not os.getenv("BASE_URL"))
        resultado = {"total": total, "esperado": consulta.esperado, "cumple": consulta.cumple(total)}
    else:
        raise ValueError("Tipo de dato no reconocido.")
    print(json.dumps(resultado, ensure_ascii=False, default=str))


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, ValueError) as exc:
        sys.exit(f"QA_BLOQUEADO: {exc}")
    except Exception:
        sys.exit("QA_BLOQUEADO: no se pudieron leer los datos o conectar con la base de datos.")
