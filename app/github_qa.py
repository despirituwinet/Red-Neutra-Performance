"""Datos y operaciones de QA sobre GitHub Projects y Releases."""
from __future__ import annotations

import datetime as dt
import math
import re
import unicodedata
import zipfile
from collections import Counter
from io import BytesIO

import httpx
from openpyxl import load_workbook

API = "https://api.github.com"
BORRADOR = "evidencias-qa-temp"
PNG = b"\x89PNG\r\n\x1a\n"
CP = re.compile(r"\bCP[-_\s]?(\d{2})[-_.\s]?(\d{2,5})(?!\d)", re.I)
FECHAS = ("fecha inicio plan", "fecha fin plan", "fecha inicio real", "fecha fin real")
HORA = "hora planificado"


class ErrorGitHub(RuntimeError):
    def __init__(self, mensaje: str, estado: int = 502):
        super().__init__(mensaje)
        self.estado = estado


def codigo_cp(valor) -> str:
    m = CP.search(str(valor or ""))
    return f"CP{m[1]}-{int(m[2]):02d}" if m else ""


def clave(valor) -> str:
    texto = unicodedata.normalize("NFD", str(valor or "").strip().casefold())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def estado_excel(valor) -> str:
    return {
        "ok": "OK", "pass": "OK", "passed": "OK", "aprobado": "OK",
        "fallido": "FALLIDO", "fail": "FALLIDO", "failed": "FALLIDO",
        "pendiente": "PENDIENTE", "no ejecutado": "PENDIENTE",
        "blocked": "BLOQUEADO", "bloqueado": "BLOQUEADO", "desestimado": "DESESTIMADO",
    }.get(clave(valor), str(valor or "PENDIENTE").strip().upper())


def _fecha(valor) -> str | None:
    if isinstance(valor, dt.datetime):
        return valor.date().isoformat()
    if isinstance(valor, dt.date):
        return valor.isoformat()
    if isinstance(valor, str):
        for formato in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d", "%d/%m/%y"):
            try:
                return dt.datetime.strptime(valor.strip(), formato).date().isoformat()
            except ValueError:
                continue
    return None


def _hora(valor) -> str | None:
    if isinstance(valor, dt.time):
        return valor.isoformat(timespec="minutes")
    if isinstance(valor, (int, float)) and math.isfinite(valor):
        return str(valor)
    if isinstance(valor, str) and valor.strip():
        return valor.strip()[:80]
    return None


def _casos_hoja(filas) -> list[dict] | None:
    for indice, fila in enumerate(filas):
        if indice >= 30:
            return None
        columnas = [clave(celda) for celda in fila]
        caso = next((i for i, c in enumerate(columnas) if c in ("caso", "id de caso")), None)
        if caso is not None and "estado" in columnas:
            break
    else:
        return None
    estado = columnas.index("estado")
    extras = {}
    for campo in (*FECHAS, HORA):
        prefijo = "hora plan" if campo == HORA else campo
        i = next((i for i, c in enumerate(columnas) if c.startswith(prefijo)), None)
        if i is not None:
            extras[campo] = i
    casos = []
    for fila in filas:
        if max(caso, estado) >= len(fila):
            continue
        cp = codigo_cp(fila[caso])
        if cp:
            datos = {}
            for campo, i in extras.items():
                if i < len(fila):
                    valor = (_hora if campo == HORA else _fecha)(fila[i])
                    if valor is not None:
                        datos[campo] = valor
            casos.append({"caso": cp, "estado": estado_excel(fila[estado]), "datos": datos})
    return casos


def leer_excel(contenido: bytes, extension: str) -> list[dict]:
    try:
        if extension == ".xls":
            import xlrd

            libro = xlrd.open_workbook(file_contents=contenido, on_demand=True)
            try:
                hojas = sorted(libro.sheet_names(), key=lambda n: n != "Matriz")
                for nombre in hojas:
                    hoja = libro.sheet_by_name(nombre)
                    filas = (
                        tuple(xlrd.xldate_as_datetime(c.value, libro.datemode)
                              if c.ctype == xlrd.XL_CELL_DATE else c.value for c in hoja.row(i))
                        for i in range(hoja.nrows)
                    )
                    casos = _casos_hoja(filas)
                    if casos:
                        return casos
            finally:
                libro.release_resources()
        else:
            with zipfile.ZipFile(BytesIO(contenido)) as zip_excel:
                if sum(a.file_size for a in zip_excel.infolist()) > 100 * 1024 * 1024:
                    raise ErrorGitHub("El contenido descomprimido del Excel supera 100 MB.", 413)
            libro = load_workbook(BytesIO(contenido), read_only=True, data_only=True)
            try:
                hojas = sorted(libro.worksheets, key=lambda h: h.title != "Matriz")
                for hoja in hojas:
                    hoja.reset_dimensions()
                    casos = _casos_hoja(iter(hoja.values))
                    if casos:
                        return casos
            finally:
                libro.close()
    except ErrorGitHub:
        raise
    except Exception:
        raise ErrorGitHub("No se pudo leer el Excel seleccionado.", 422) from None
    raise ErrorGitHub("El Excel necesita casos CP y las columnas «Caso» o «ID de caso» y «Estado».", 422)


class GitHub:
    def __init__(self, cliente: httpx.Client):
        self.cliente = cliente
        self.sso_pendiente = False

    def enviar(self, metodo: str, ruta: str, **opciones) -> httpx.Response:
        url = ruta if ruta.startswith("https://uploads.github.com/") else API + ruta
        try:
            r = self.cliente.request(metodo, url, **opciones)
        except httpx.RequestError:
            raise ErrorGitHub("No se pudo conectar con GitHub. Revisa si se aplicó algún cambio antes de reintentar.") from None
        sso = r.headers.get("x-github-sso", "").partition(";")[0].strip().casefold()
        if sso in ("required", "partial-results"):
            self.sso_pendiente = True
        if r.status_code == 403 and sso == "required":
            raise ErrorGitHub("La organización requiere autorizar el token mediante SSO.", 403)
        if r.status_code == 403 and r.headers.get("x-ratelimit-remaining") == "0":
            raise ErrorGitHub("GitHub alcanzó el límite de solicitudes. Espera antes de volver a intentar.", 429)
        if r.status_code >= 300:
            mensajes = {
                401: "GitHub rechazó el token. Ingresa un token vigente.",
                403: "GitHub rechazó el acceso. Revisa los permisos, la autorización de la organización o el límite de solicitudes.",
                404: "GitHub no encontró el recurso o el token no tiene acceso.",
                422: "GitHub no aceptó la operación para este recurso.",
                429: "GitHub alcanzó el límite de solicitudes. Espera antes de volver a intentar.",
            }
            raise ErrorGitHub(mensajes.get(r.status_code, f"GitHub devolvió HTTP {r.status_code}."),
                              r.status_code if r.status_code in mensajes else 502)
        return r

    def paginas(self, ruta: str, **filtros):
        pagina = 1
        while True:
            r = self.enviar("GET", ruta, params={**filtros, "per_page": 100, "page": pagina})
            yield from r.json()
            if "next" not in r.links:
                return
            pagina += 1

    def repositorios_cuenta(self):
        return self.paginas("/user/repos", visibility="all", sort="full_name",
                            affiliation="owner,collaborator,organization_member")

    def catalogo_repositorios(self, organizacion: str) -> dict:
        cuenta = self.enviar("GET", "/user").json()["login"]
        repos: dict[str, str] = {}
        organizaciones = {organizacion.casefold(): organizacion} if organizacion else {}
        avisos = []

        try:
            for repo in self.repositorios_cuenta():
                nombre = repo["full_name"]
                repos[nombre.casefold()] = nombre
                owner = repo.get("owner") or {}
                if owner.get("type") == "Organization" and owner.get("login"):
                    organizaciones.setdefault(owner["login"].casefold(), owner["login"])
        except ErrorGitHub as e:
            if e.estado in (401, 429):
                raise
            avisos.append(f"Cuenta de GitHub: {e}")

        try:
            for org in self.paginas("/user/orgs"):
                organizaciones.setdefault(org["login"].casefold(), org["login"])
        except ErrorGitHub as e:
            if e.estado == 401:
                raise
            if e.estado != 403:
                avisos.append(f"Detección de organizaciones: {e}")

        for org in organizaciones.values():
            try:
                for repo in self.paginas(f"/orgs/{org}/repos", type="all", sort="full_name"):
                    nombre = repo["full_name"]
                    repos.setdefault(nombre.casefold(), nombre)
            except ErrorGitHub as e:
                if e.estado == 401:
                    raise
                avisos.append(f"{org}: {e}")
                if e.estado == 429:
                    break

        if self.sso_pendiente:
            avisos.append("GitHub informó que hay organizaciones pendientes de autorización SSO. El listado puede estar incompleto.")
        if organizacion and not any(nombre.startswith(organizacion.casefold() + "/") for nombre in repos):
            avisos.append(f"El token no devolvió repositorios de {organizacion}. Revisa su propietario y los repositorios autorizados.")
        return {"cuenta": cuenta, "repositorios": sorted(repos.values(), key=str.casefold),
                "organizaciones": sorted(organizaciones.values(), key=str.casefold), "avisos": avisos}

    def consultar(self, query: str, variables: dict, *, parcial: bool = False) -> dict:
        r = self.enviar("POST", "/graphql", json={"query": query, "variables": variables}).json()
        if parcial:
            return r
        if r.get("errors"):
            if any(e.get("type") in ("FORBIDDEN", "INSUFFICIENT_SCOPES") for e in r["errors"]):
                raise ErrorGitHub("El token no tiene acceso de lectura a GitHub Projects.", 403)
            raise ErrorGitHub("GitHub no pudo consultar el tablero seleccionado.")
        return r.get("data") or {}

    def conexion(self, query: str, variables: dict, extraer):
        cursor = None
        while True:
            datos = extraer(self.consultar(query, {**variables, "cursor": cursor}))
            yield from (n for n in datos["nodes"] if n)
            pagina = datos["pageInfo"]
            if not pagina["hasNextPage"]:
                return
            cursor = pagina["endCursor"]

    def proyectos(self, owner: str, repo: str):
        return list(self.conexion(LISTAR_PROYECTOS, {"owner": owner, "repo": repo},
                                  lambda d: _repo_owner(d)["projectsV2"]))

    def proyectos_del_propietario(self, owner: str, tipo: str):
        campo = "organization" if tipo == "organizacion" else "user"
        consulta = LISTAR_PROYECTOS_DEL_PROPIETARIO.replace("CAMPO_PROPIETARIO", campo)

        def extraer(datos):
            propietario = datos.get("owner")
            if not propietario:
                raise ErrorGitHub("Este propietario no está disponible para el token de GitHub.", 404)
            return propietario["projectsV2"]

        return list(self.conexion(consulta, {"owner": owner}, extraer))

    def tablero(self, owner: str, repo: str, numero: int) -> dict:
        datos = self.consultar(OBTENER_PROYECTO, {"owner": owner, "repo": repo, "numero": numero})
        proyecto = _repo_owner(datos).get("projectV2")
        if not proyecto:
            raise ErrorGitHub("El proyecto no existe o no está disponible para este token.", 404)
        variables = {"id": proyecto["id"]}
        campos = list(self.conexion(CAMPOS, variables, lambda d: d["node"]["fields"]))
        nombres = {clave(c["name"]): c["name"] for c in campos if c.get("name")}
        variables.update({alias: nombres.get(campo, campo) for campo, alias in ALIAS.items()})
        issues = []
        for item in self.conexion(ITEMS, variables, lambda d: d["node"]["items"]):
            issue = item.get("content") or {}
            if item["isArchived"] or (issue.get("repository") or {}).get("nameWithOwner", "").casefold() != f"{owner}/{repo}".casefold():
                continue
            valores = {}
            for campo, alias in ALIAS.items():
                dato = item.get(alias) or {}
                nombre = "qa" if campo == "estadoqa" else campo
                valores[nombre] = next((dato[k] for k in ("name", "date", "number", "text") if k in dato), None)
            issues.append({
                "item": item["id"], "numero": issue["number"], "titulo": issue["title"],
                "abierto": issue["state"] == "OPEN", "caso": codigo_cp(issue["title"]),
                "padre": issue["parent"], "valores": valores,
            })
        return {"id": proyecto["id"], "titulo": proyecto["title"], "campos": campos, "issues": issues}


def _repo_owner(data: dict) -> dict:
    repo = data.get("repository") or {}
    if not repo:
        raise ErrorGitHub("El repositorio no está disponible para este token.", 404)
    return repo["owner"]


FRAGMENTO_PROYECTOS = """
fragment Proyectos on ProjectV2Connection {
  nodes { number title closed repositories(first:20) { nodes { nameWithOwner } } }
  pageInfo { hasNextPage endCursor }
}
"""

LISTAR_PROYECTOS = """
query($owner:String!, $repo:String!, $cursor:String) {
  repository(owner:$owner, name:$repo) { owner {
    ... on Organization { projectsV2(first:50, after:$cursor) { ...Proyectos } }
    ... on User { projectsV2(first:50, after:$cursor) { ...Proyectos } }
  } }
}
""" + FRAGMENTO_PROYECTOS

LISTAR_PROYECTOS_DEL_PROPIETARIO = """
query($owner:String!, $cursor:String) {
  owner: CAMPO_PROPIETARIO(login:$owner) {
    projectsV2(first:50, after:$cursor) { ...Proyectos }
  }
}
""" + FRAGMENTO_PROYECTOS

OBTENER_PROYECTO = """
query($owner:String!, $repo:String!, $numero:Int!) {
  repository(owner:$owner, name:$repo) { owner {
    ... on Organization { projectV2(number:$numero) { id title } }
    ... on User { projectV2(number:$numero) { id title } }
  } }
}
"""
CAMPOS = """
query($id:ID!, $cursor:String) {
  node(id:$id) { ... on ProjectV2 {
    fields(first:50, after:$cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        ... on ProjectV2Field { id name dataType }
        ... on ProjectV2SingleSelectField { id name dataType options { id name } }
      }
    }
  } }
}
"""
ALIAS = {"status": "status", "estadoqa": "qa",
         **dict(zip((*FECHAS, HORA), ("inicioPlan", "finPlan", "inicioReal", "finReal", "horaPlan")))}
_VARIABLES_CAMPOS = ", ".join(f"${alias}:String!" for alias in ALIAS.values())
ITEMS = "query($id:ID!, $cursor:String, " + _VARIABLES_CAMPOS + ") {\n" + """
  node(id:$id) { ... on ProjectV2 {
    items(first:50, after:$cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        id isArchived
        content { ... on Issue {
          number title state repository { nameWithOwner }
          parent { number title parent { number title parent { number title } } }
        } }
""" + "".join(f"        {alias}: fieldValueByName(name:${alias}) {{ ...Valor }}\n"
              for alias in ALIAS.values()) + """
      }
    }
  } }
}
fragment Valor on ProjectV2ItemFieldValue {
  ... on ProjectV2ItemFieldSingleSelectValue { name }
  ... on ProjectV2ItemFieldDateValue { date }
  ... on ProjectV2ItemFieldNumberValue { number }
  ... on ProjectV2ItemFieldTextValue { text }
}
"""


def objetivos(estado: str, status_ok: str, qa_ok: str) -> tuple[str, str]:
    return {
        "OK": (status_ok, qa_ok), "PENDIENTE": ("Backlog", "No ejecutado"),
        "FALLIDO": ("Desarrollo", "Failed"), "BLOQUEADO": ("Blocked", "Blocked"),
        "DESESTIMADO": ("", "Desestimado"),
    }.get(estado_excel(estado), ("", ""))


def planificar(tablero: dict, casos: list[dict], numeros: set[int], status_ok: str, qa_ok: str):
    campos = {clave(c["name"]): c for c in tablero["campos"] if c}
    if any(campos.get(k, {}).get("dataType") != "SINGLE_SELECT" for k in ("status", "estadoqa")):
        raise ErrorGitHub("El tablero necesita los campos de selección «Status» y «EstadoQA».", 422)
    for k, valor in (("status", status_ok), ("estadoqa", qa_ok)):
        if not any(clave(op["name"]) == clave(valor) for op in campos[k]["options"]):
            raise ErrorGitHub(f"El tablero no ofrece la opción seleccionada para {campos[k]['name']}.", 422)

    por_cp = Counter(i["caso"] for i in tablero["issues"] if i["caso"])
    por_excel = Counter(c["caso"] for c in casos)
    excel = {c["caso"]: c for c in casos}
    cambios, avisos = [], []
    for issue in tablero["issues"]:
        cp = issue["caso"]
        if not cp or issue["numero"] not in numeros or cp not in excel:
            continue
        if por_cp[cp] > 1 or por_excel[cp] > 1:
            avisos.append(f"{cp}: hay coincidencias duplicadas. El caso se omitió.")
            continue
        caso = excel[cp]
        estado, qa = objetivos(caso["estado"], status_ok, qa_ok)
        candidatos = {"status": estado, "estadoqa": qa, **caso["datos"]}
        for nombre, nuevo in candidatos.items():
            campo = campos.get(nombre)
            if not nuevo or not campo:
                continue
            anterior = issue["valores"].get("qa" if nombre == "estadoqa" else nombre)
            if campo["dataType"] == "SINGLE_SELECT":
                opcion = next((op for op in campo["options"] if clave(op["name"]) == clave(nuevo)), None)
                if not opcion:
                    avisos.append(f"{cp}: {campo['name']} no tiene la opción «{nuevo}».")
                    continue
                valor = {"singleSelectOptionId": opcion["id"]}
                nuevo = opcion["name"]
            elif campo["dataType"] == "DATE" and nombre in FECHAS and _fecha(nuevo):
                valor = {"date": _fecha(nuevo)}
            elif campo["dataType"] == "NUMBER" and nombre == HORA:
                try:
                    numero = float(nuevo.replace(",", "."))
                    if not math.isfinite(numero):
                        raise ValueError
                except ValueError:
                    avisos.append(f"{cp}: la hora planificada debe ser numérica en este tablero.")
                    continue
                valor = {"number": numero}
                nuevo = numero
            elif campo["dataType"] == "TEXT" and nombre == HORA:
                valor = {"text": nuevo}
            else:
                continue
            if anterior != nuevo:
                cambios.append({
                    "caso": cp, "numero": issue["numero"], "campo": campo["name"], "anterior": anterior,
                    "nuevo": nuevo, "input": {"projectId": tablero["id"], "itemId": issue["item"],
                                             "fieldId": campo["id"], "value": valor},
                })
    return sorted(cambios, key=lambda c: (c["numero"], c["campo"])), sorted(set(avisos))


def aplicar(gh: GitHub, cambios: list[dict]) -> list[dict]:
    resultados = []
    for inicio in range(0, len(cambios), 10):
        lote = cambios[inicio:inicio + 10]
        variables = {f"i{i}": c["input"] for i, c in enumerate(lote)}
        firma = ", ".join(f"${nombre}:UpdateProjectV2ItemFieldValueInput!" for nombre in variables)
        acciones = " ".join(f"{nombre}:updateProjectV2ItemFieldValue(input:${nombre}){{projectV2Item{{id}}}}"
                            for nombre in variables)
        try:
            r = gh.consultar(f"mutation({firma}){{{acciones}}}", variables, parcial=True)
        except ErrorGitHub as e:
            resultados.extend({"caso": c["caso"], "campo": c["campo"], "error": str(e)}
                              for c in cambios[inicio:])
            break
        for i, c in enumerate(lote):
            dato = (r.get("data") or {}).get(f"i{i}") or {}
            resultados.append({"caso": c["caso"], "campo": c["campo"],
                               "error": "" if dato.get("projectV2Item") else "GitHub no confirmó el cambio."})
    return resultados
