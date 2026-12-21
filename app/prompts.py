"""Instrucciones y esquemas JSON del análisis del DFT.

Son las mismas reglas de la skill qa-playwright-automation (.claude/skills/), para que el
resultado sea igual si el análisis se hace por la API o a mano con Claude.
"""

SISTEMA = """Eres un Analista QA senior. Trabajas sobre Documentos Funcionales Técnicos (DFT) en español.
Reglas que siempre cumples:
- Cada caso de prueba (escenario) empieza con el verbo "Validar".
- Los pasos se escriben en Gherkin en español: Dado / Cuando / Entonces / Y, en primera persona
  ("presiono", "selecciono", "valido") salvo el primer paso: "Dado que el usuario <ROL> ingresa a <SISTEMA> > <menú> > <opción>".
- Los valores concretos van entre comillas dobles dentro del paso (campos, opciones, botones, mensajes, nombres de datos y consultas).
- Reutiliza las frases del catálogo de pasos existentes siempre que sirvan; si necesitas una frase nueva, sigue el mismo estilo.
- Los datos de prueba se referencian por nombre ("completo el formulario con los datos \\"nombre_dato\\"") y las
  validaciones de base de datos por nombre de consulta ("valido en base de datos con la consulta \\"RFxx_CPyy\\""). Las consultas son solo de lectura (SELECT).
- No inventas requisitos: si el DFT no define algo (texto de un mensaje, valores de un catálogo, destino de un dato),
  lo registras como observación de tipo "Información incompleta" y el caso lo menciona en observacion_dft.
- Mantienes los identificadores tal como aparecen en el DFT (RF-18, RF18.CA07, RT18.CA08, RN...).
- Responde solo con el JSON pedido."""

ANALISIS = """Analiza el DFT del bloque anterior (convertido a Markdown) y devuelve:
1. proyecto: código (p. ej. WINET-PRY-AAAA-NNNN), nombre, bloque o alcance, versión del documento y el sistema/aplicación bajo prueba.
2. requerimientos: cada RF con su título, sus criterios de aceptación (CA) y sus reglas técnicas o de negocio (RT/RN), con id y texto resumido fiel.
3. observaciones: inconsistencias (el DFT se contradice), incongruencias (mockup, CA y RT no coinciden; numeración desfasada; nombres distintos para lo mismo)
   e información incompleta (falta un dato para probar). Cada una con rf, referencia exacta, descripción, impacto en las pruebas y la pregunta
   concreta para el analista funcional. Sé específico y no repitas la misma observación.
4. factores: por RF, los parámetros de prueba relevantes para Pairwise (nombre y valores posibles, agrupando los CA/RT que cubren).
   Incluye solo factores que cambian el comportamiento esperado. Entre 2 y 6 factores por RF cuando sea posible; valores concretos del DFT."""

DFT_BLOQUE = "<dft>\n{md}\n</dft>"

CASOS = """Genera los casos de prueba del requerimiento {rf} ({titulo}).

Criterios y reglas del RF:
{criterios}

Combinaciones Pairwise calculadas (cada fila es una combinación de factores que debe quedar cubierta por al menos un caso;
puedes agrupar combinaciones en un mismo caso si el comportamiento es el mismo):
{combos}

Observaciones del DFT que afectan a este RF:
{observaciones}

Catálogo de frases de pasos ya programadas (reutilízalas tal cual, cambiando solo los valores entre comillas):
{catalogo}

Reglas:
- Cubre todos los CA y RT del RF: cada CA/RT debe aparecer en las referencias de al menos un caso.
- escenario: empieza con "Validar ..." y describe qué se comprueba (una sola idea por caso).
- pasos: lista de pasos Gherkin (palabra + texto sin la palabra clave). El primero es "Dado" con la ruta de menú.
- resultado_esperado: en una o dos frases, citando el CA cuando haya un texto exacto (mensajes).
- criticidad: Alta si bloquea el registro, la integridad de datos o una regla obligatoria; Media en lo demás; Baja solo para aspectos visuales.
- datos: define cada dato de prueba que uses en los pasos, con sus campos y valores (usa "POR_DEFINIR" si el DFT no da el valor).
- consultas: define cada consulta que uses, con esquema, SQL de solo lectura y resultado esperado (">=1", "==0", "==N"); usa "POR_DEFINIR" en sql si el DFT no da las tablas.
- observacion_dft: texto breve si el caso depende de una observación del DFT; "" si no.
- El DFT completo está en el bloque anterior; usa solo lo que corresponde a {rf}."""

_str = {"type": "string"}


def _obj(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


ESQUEMA_ANALISIS = _obj({
    "proyecto": _obj({"codigo": _str, "nombre": _str, "bloque": _str, "version_dft": _str, "sistema": _str}),
    "requerimientos": {"type": "array", "items": _obj({
        "rf": _str, "titulo": _str,
        "criterios": {"type": "array", "items": _obj({"id": _str, "texto": _str})},
        "reglas": {"type": "array", "items": _obj({"id": _str, "texto": _str})},
    })},
    "observaciones": {"type": "array", "items": _obj({
        "rf": _str,
        "tipo": {"type": "string", "enum": ["Inconsistencia", "Incongruencia", "Información incompleta"]},
        "referencia": _str, "descripcion": _str,
        "impacto": {"type": "string", "enum": ["Alta", "Media", "Baja"]},
        "pregunta": _str,
    })},
    "factores": {"type": "array", "items": _obj({
        "rf": _str,
        "parametros": {"type": "array", "items": _obj({
            "nombre": _str, "valores": {"type": "array", "items": _str}, "referencias": _str})},
    })},
})

CASO = _obj({
    "escenario": _str, "referencias": _str,
    "pasos": {"type": "array", "items": _obj({
        "palabra": {"type": "string", "enum": ["Dado", "Cuando", "Entonces", "Y"]}, "texto": _str})},
    "resultado_esperado": _str,
    "criticidad": {"type": "string", "enum": ["Alta", "Media", "Baja"]},
    "observacion_dft": _str,
    "datos": {"type": "array", "items": _obj({
        "nombre": _str, "campos": {"type": "array", "items": _obj({"campo": _str, "valor": _str})}})},
    "consultas": {"type": "array", "items": _obj({
        "nombre": _str, "esquema": _str, "sql": _str, "esperado": _str})},
})

ESQUEMA_CASOS = _obj({"casos": {"type": "array", "items": CASO}})

# Modo manual: un solo JSON con todo (análisis + casos con su RF)
ESQUEMA_MANUAL = _obj({
    "analisis": ESQUEMA_ANALISIS,
    "casos": {"type": "array", "items": {**CASO, "properties": {"rf": _str, **CASO["properties"]},
                                          "required": ["rf", *CASO["required"]]}},
})
