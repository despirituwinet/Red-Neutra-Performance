"""Análisis del DFT con la API de DeepSeek / OpenAI / Anthropic (o en modo manual)."""
from __future__ import annotations

import json
import os
from difflib import get_close_matches
from typing import Callable

import httpx
from openai import OpenAI, AuthenticationError, RateLimitError, APIStatusError, APIError
from app import prompts, ia_config

TEMPERATURA = float(os.getenv("QA_TEMPERATURA", "0.2"))
MODELO_ENV = os.getenv("QA_IA_MODELO", "deepseek-chat")


class IAError(RuntimeError):
    pass


class IAFormatoError(IAError):
    pass


def _mensaje_limite(error: RateLimitError, proveedor: str) -> str:
    mensajes = {
        "credit_balance_exhausted": "El proveedor indica que el saldo de créditos de la API se agotó. Revisa la facturación de la organización de la clave.",
        "organization_usage_limit_exceeded": "La organización alcanzó su límite de uso de la API. Revisa sus límites de uso.",
        "organization_spend_limit_exceeded": "La organización alcanzó su límite de gasto de la API. Revisa sus límites de gasto.",
        "project_spend_limit_exceeded": "El proyecto alcanzó su límite de gasto de la API. Revisa la configuración del proyecto.",
        "api_key_spend_limit_exceeded": "La clave alcanzó su límite de gasto de la API. Revisa la configuración de esa clave.",
    }
    codigo = error.code if isinstance(error.code, str) else ""
    if codigo in mensajes:
        return mensajes[codigo]
    if "insufficient_quota" in (codigo, error.type):
        return "Cuota insuficiente de la API. Revisa el saldo y los límites del proyecto en la plataforma del proveedor."
    if codigo in ("rate_limit_exceeded", "slow_down", "files_api_rate_limit_exceeded") or (
        error.type == "rate_limit_error" or proveedor == "deepseek"
    ):
        return "Límite temporal de solicitudes o tokens. Espera un momento y vuelve a probar."
    return "El proveedor respondió HTTP 429 sin especificar la causa. Revisa la cuota y los límites de solicitudes."


def disponible(cfg: dict | None = None) -> tuple[bool, str]:
    if cfg is None:
        cfg = ia_config.cargar()
    if cfg["caducada"]:
        return False, "Revisa la clave del proveedor activo en el panel de IA"
    if cfg["api_key"]:
        return True, f"API key configurada ({cfg['proveedor']})"
    return False, "No hay API key configurada: se usará el modo manual"


# Sin estos campos el resultado no sirve; los demás, si faltan, quedan vacíos.
_ESENCIALES = {"analisis", "requerimientos", "criterios", "parametros", "valores", "casos", "modificados", "nuevos",
               "retirados", "elementos", "rf", "id", "escenario", "pasos", "texto", "nombre"}


def _ajustar(dato, esquema: dict, ruta: str, graves: list[str], leves: list[str]):
    """Lleva la respuesta al esquema y anota lo que falta (DeepSeek no garantiza el formato pedido)."""
    tipo = esquema["type"]
    if isinstance(tipo, list):
        return dato if isinstance(dato, str) else None
    if tipo == "string":
        if isinstance(dato, dict):
            graves.append(ruta)
            return ""
        texto = "; ".join(map(str, dato)) if isinstance(dato, list) else "" if dato is None else str(dato)
        opciones = esquema.get("enum")
        if opciones and texto not in opciones:
            leves.append(ruta)
            parecida = get_close_matches(texto.strip().capitalize(), opciones, 1)
            return parecida[0] if parecida else "Media" if "Media" in opciones else opciones[-1]
        return texto
    if tipo == "array":
        if not isinstance(dato, list):
            graves.append(ruta)
            return []
        return [_ajustar(d, esquema["items"], f"{ruta}[{i}]", graves, leves) for i, d in enumerate(dato, 1)]
    if tipo != "object":
        return dato
    if not isinstance(dato, dict):
        graves.append(ruta)
        dato = {}
    salida = {}
    for clave, sub in esquema["properties"].items():
        aqui = f"{ruta}.{clave}".lstrip(".")
        if clave in dato:
            salida[clave] = _ajustar(dato[clave], sub, aqui, graves, leves)
        else:
            (graves if clave in _ESENCIALES else leves).append(aqui)
            vacio = {"array": [], "object": {}}.get(sub["type"] if isinstance(sub["type"], str) else "", None)
            salida[clave] = _ajustar(vacio, sub, aqui, [], [])
    return salida


def _solicitar_deepseek(cfg: dict, mensajes: list[dict], esquema: dict, limite: int | None,
                        log: Callable[[str], None]) -> dict:
    """DeepSeek no recibe el esquema por la API: va escrito en el mensaje y la respuesta se revisa aquí."""
    formato = ("\n\nDevuelve un solo objeto JSON con exactamente estas claves y tipos (JSON Schema):\n"
               + json.dumps(esquema, ensure_ascii=False))
    aviso = ""
    for intento in (1, 2):
        ultimo = {**mensajes[-1], "content": mensajes[-1]["content"] + formato + aviso}
        graves, leves = [], []
        try:
            resultado = _ajustar(_llamar_api(cfg, [*mensajes[:-1], ultimo], esquema, limite, log), esquema, "", graves, leves)
        except IAFormatoError:
            if intento == 2:
                raise
            graves.append("JSON válido")
        if not graves:
            break
        if intento == 1:
            log(f"DeepSeek no respetó el formato (falta {', '.join(graves[:3])}). Se pide de nuevo…")
            aviso = f"\n\nTu respuesta anterior no cumplió el formato. Faltó: {', '.join(graves[:10])}."
    otros = [g for g in graves if "factores" not in g]
    if otros:
        raise IAError(f"DeepSeek no respetó el formato pedido (falta {', '.join(otros[:3])}). Vuelve a intentarlo o usa otro modelo.")
    if graves:
        log(f"Aviso: DeepSeek no definió bien {len(graves)} factores; esos RF pueden quedar sin combinaciones Pairwise.")
    if leves:
        log(f"Aviso: {len(leves)} campos llegaron vacíos o con otro valor (p. ej. {', '.join(leves[:3])}).")
    return resultado


def _solicitar_json(cfg: dict, mensajes: list[dict], esquema: dict, limite: int | None,
                    log: Callable[[str], None]) -> dict:
    solicitar = _solicitar_deepseek if cfg["proveedor"] == "deepseek" else _llamar_api
    return solicitar(cfg, mensajes, esquema, limite, log)


def _recibir(client: OpenAI, **peticion) -> tuple[str, str | None, object]:
    """Lee la respuesta por partes: una de varios minutos no vence por tiempo de espera."""
    partes, fin, uso = [], None, None
    with client.chat.completions.create(stream=True, stream_options={"include_usage": True}, **peticion) as flujo:
        for parte in flujo:
            uso = parte.usage or uso
            for opcion in parte.choices:
                partes.append(opcion.delta.content or "")
                fin = opcion.finish_reason or fin
    return "".join(partes), fin, uso


def _llamar_api(cfg: dict, mensajes: list[dict], esquema: dict, limite: int | None,
                log: Callable[[str], None], *, prueba: bool = False) -> dict:
    proveedor, modelo, api_key = cfg["proveedor"], cfg["modelo"], cfg["api_key"]
    if not api_key:
        raise IAError("Pega una API key para conectar este proveedor.")
    url = ia_config.PROVEEDORES[proveedor]["url_base"]
    maximo = 64_000 if modelo.startswith("claude-haiku-4-5") else 128_000   # un DFT de 24 RF necesita unos 50 000
    if proveedor == "deepseek":
        formato = {"type": "json_object"}
        opciones = {"max_tokens": limite or maximo, "temperature": TEMPERATURA, "extra_body": {"thinking": {"type": "disabled"}}}
    else:   # Claude y GPT-6 razonan antes de responder: gastan parte del límite y no aceptan temperature
        formato = {"type": "json_schema", "json_schema": {"name": "resultado_qa", "strict": True, "schema": esquema}}
        opciones = {"max_completion_tokens" if proveedor == "openai" else "max_tokens": limite * 2 if limite else maximo}
        if proveedor == "openai" and not limite:   # sin tope rige el máximo del modelo y no se reserva cuota por minuto
            opciones = {}
    cliente_opts = {"timeout": 60, "max_retries": 0} if prueba else {}
    try:
        with OpenAI(api_key=api_key, base_url=url, **cliente_opts) as client:
            texto, fin, uso = _recibir(client, model=modelo, messages=mensajes, response_format=formato, **opciones)
    except AuthenticationError:
        if not prueba:
            ia_config.marcar_caducada(proveedor, api_key)
        raise IAError("La API rechazó la clave. Verifica la credencial del proveedor.") from None
    except RateLimitError as e:
        raise IAError(_mensaje_limite(e, proveedor)) from None
    except APIStatusError as e:
        motivo = {400: "Revisa el modelo y su configuración.", 402: "Revisa el saldo del proveedor.",
                  403: "La clave no tiene permiso para este modelo.",
                  404: "El modelo elegido no está disponible."}.get(e.status_code, "Intenta de nuevo.")
        raise IAError(f"El proveedor respondió HTTP {e.status_code}. {motivo}") from None
    except (APIError, httpx.TransportError):
        raise IAError("El servidor no pudo conectarse con el proveedor o se cortó la conexión.") from None

    if uso:
        log(f"API {proveedor}: {uso.prompt_tokens} tokens de entrada, {uso.completion_tokens} de salida")
    if fin == "length":
        raise IAError("La respuesta del modelo quedó cortada por su longitud. Prueba con otro modelo o divide el DFT.")
    try:
        resultado = json.loads(texto)
    except json.JSONDecodeError as e:
        raise IAFormatoError("El modelo no devolvió una respuesta JSON válida.") from e
    if not isinstance(resultado, dict):
        raise IAFormatoError("El modelo no devolvió un objeto JSON.")
    return resultado


def probar_conexion(proveedor: str, modelo: str, api_key: str) -> str:
    cfg = ia_config.cargar(proveedor)
    cfg.update(modelo=modelo, api_key=api_key or cfg["api_key"])
    esquema = {"type": "object", "properties": {"ok": {"type": "boolean"}},
               "required": ["ok"], "additionalProperties": False}
    resultado = _llamar_api(cfg, [{"role": "user", "content": 'Responde únicamente el JSON {"ok":true}.'}],
                             esquema, 1024, lambda _: None, prueba=True)
    if resultado.get("ok") is not True:
        raise IAError("El modelo respondió, pero no confirmó la prueba de conexión.")
    return f"Conexión correcta con {ia_config.PROVEEDORES[proveedor]['nombre']} · {modelo}."


def _llamar(md: str, instruccion: str, esquema: dict, log: Callable[[str], None], cfg: dict | None,
            anexos: str = "") -> dict:
    mensajes = [
        {"role": "system", "content": prompts.SISTEMA},
        {"role": "user", "content": f"{prompts.documentos(md, anexos)}\n\n{instruccion}"},
    ]
    return _solicitar_json(cfg if cfg is not None else ia_config.cargar(), mensajes, esquema, None, log)


def analizar(md: str, log, *, cfg: dict | None = None, anexos: str = "") -> dict:
    return _llamar(md, prompts.ANALISIS, prompts.ESQUEMA_ANALISIS, log, cfg, anexos)


def generar_casos(md: str, req: dict, combos: list[dict], observaciones: list[dict],
                  catalogo: list[str], log, *, cfg: dict | None = None, anexos: str = "") -> list[dict]:
    crit = "\n".join(f"- {c['id']}: {c['texto']}" for c in req["criterios"] + req["reglas"]) or "(sin CA/RT)"
    comb = "\n".join(f"{i+1}. " + "; ".join(f"{k} = {v}" for k, v in c.items())
                     for i, c in enumerate(combos)) or "(sin factores: generar por CA/RT)"
    obs = "\n".join(f"- [{o['tipo']}] {o['referencia']}: {o['descripcion']}" for o in observaciones) or "(ninguna)"
    cat = "\n".join(f"- {p}" for p in catalogo)
    instr = prompts.CASOS.format(rf=req["rf"], titulo=req["titulo"], criterios=crit, combos=comb,
                                 observaciones=obs, catalogo=cat)
    return _llamar(md, instr, prompts.ESQUEMA_CASOS, log, cfg, anexos)["casos"]


def analizar_html(html: str, log: Callable[[str], None]) -> dict:
    prompt = f"""Analiza este HTML de una página web y devuelve un JSON con todos los elementos interactivos (links, botones, menús, campos).

Para cada elemento, incluye:
- tipo: tag o rol (link, button, menuitem, input, select, etc.)
- texto: texto visible o label
- selector: selector CSS o XPath de Playwright para encontrarlo (preferible get_by_role o get_by_text, pero puedes usar CSS/XPath)
- iframe: selector del iframe si está dentro de uno (o null)
- requiere_hover: selector del elemento padre que hay que hoverear antes (o null)

HTML:
{html[:200000]}

Devuelve un JSON con la estructura: {{"elementos": [{{"tipo": "...", "texto": "...", "selector": "...", "iframe": null, "requiere_hover": null}}]}}
"""
    mensajes = [{"role": "system", "content": "Analiza el HTML. Devuelve solo JSON."},
                {"role": "user", "content": prompt}]
    esquema = prompts._obj({"elementos": {"type": "array", "items": prompts._obj({
        "tipo": {"type": "string"}, "texto": {"type": "string"}, "selector": {"type": "string"},
        "iframe": {"type": ["string", "null"]}, "requiere_hover": {"type": ["string", "null"]}
    })}})
    return _solicitar_json(ia_config.cargar(), mensajes, esquema, 8192, log)


def _aviso_adjuntar(adjuntar: list[str] | None) -> str:
    if not adjuntar:
        return ""
    return ("\nAdjunta también estos archivos del proyecto, porque su contenido no está en este texto:\n"
            + "\n".join(f"- {n}" for n in adjuntar) + "\n")


def paquete_manual(md: str, catalogo: list[str], anexos: str = "", adjuntar: list[str] | None = None) -> str:
    cat = "\n".join(f"- {p}" for p in catalogo)
    return f"""# Paquete de análisis del DFT (modo manual)

Pega este archivo completo en ChatGPT/DeepSeek.
Devuelve **un solo archivo JSON** y súbelo en la app.
{_aviso_adjuntar(adjuntar)}
## Instrucciones del sistema
{prompts.SISTEMA}

## Tarea
1. {prompts.ANALISIS}
2. Para cada RF, genera casos con estas reglas:
{prompts.CASOS.format(rf="cada RF", titulo="", criterios="(los del punto 1)", combos="(Pairwise)", observaciones="(las del punto 1)", catalogo=cat)}

## Esquema JSON de la respuesta
```json
{json.dumps(prompts.ESQUEMA_MANUAL, ensure_ascii=False, indent=1)}
```

{prompts.documentos(md, anexos)}
"""


# ------------------------------------------------------------------ nueva versión de la documentación
def comparar(md: str, suite: str, diferencias: str, log, *, cfg: dict | None = None, anexos: str = "") -> dict:
    """Qué casos de la testsuite actual cambian con la documentación nueva (sin escribir sus pasos)."""
    instr = f"{prompts.VERSION_BLOQUE.format(suite=suite, diferencias=diferencias)}\n\n{prompts.COMPARAR_API}"
    return _llamar(md, instr, prompts.ESQUEMA_COMPARAR, log, cfg, anexos)


def generar_cambios(md: str, req: dict, suite: str, modificar: list[dict], nuevos: list[dict], catalogo: list[str],
                    log, *, cfg: dict | None = None, anexos: str = "") -> dict:
    """Escribe completos los casos modificados y nuevos de un RF."""
    lineas = lambda xs: "\n".join(xs) or "(ninguno)"
    instr = prompts.CAMBIOS.format(
        rf=req["rf"], titulo=req["titulo"], catalogo=lineas([f"- {c}" for c in catalogo]),
        criterios=lineas([f"- {c['id']}: {c['texto']}" for c in req["criterios"] + req["reglas"]]),
        modificar=lineas([f"- {m['id']}: {m['motivo']}" for m in modificar]),
        nuevos=lineas([f"- {n['escenario']} (motivo: {n['motivo']})" for n in nuevos]))
    instr = f"<casos_actuales_del_rf>\n{suite}\n</casos_actuales_del_rf>\n\n{instr}"
    return _llamar(md, instr, prompts.ESQUEMA_CAMBIOS, log, cfg, anexos)


def paquete_version(md: str, catalogo: list[str], suite: str, diferencias: str, n: int, anexos: str = "",
                    adjuntar: list[str] | None = None) -> str:
    cat = "\n".join(f"- {p}" for p in catalogo)
    return f"""# Paquete de comparación de la versión v{n} (modo manual)

Pega este archivo completo en la IA que prefieras.
Devuelve **un solo archivo JSON** con los cambios frente a la v{n - 1} y súbelo en la app.
{_aviso_adjuntar(adjuntar)}
## Instrucciones del sistema
{prompts.SISTEMA}

## Tarea
{prompts.COMPARAR}

Reglas para escribir los casos modificados y nuevos:
{prompts.REGLAS_CASO}
- En los casos modificados conserva los pasos y los nombres de datos y consultas que no cambian.

Catálogo de frases de pasos ya programadas (reutilízalas tal cual, cambiando solo los valores entre comillas):
{cat}

## Esquema JSON de la respuesta
```json
{json.dumps(prompts.ESQUEMA_VERSION, ensure_ascii=False, indent=1)}
```

{prompts.documentos(md, anexos)}

{prompts.VERSION_BLOQUE.format(suite=suite, diferencias=diferencias)}
"""
