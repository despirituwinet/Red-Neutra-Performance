---
name: qa-playwright-automation
description: Flujo QA de DFT a testsuite y automatización Playwright + pytest-bdd (Gherkin en español, casos "Validar…") de la app Gestión automatizada QA. Úsala para analizar un DFT, generar o revisar la testsuite, o programar pasos nuevos.
---
# QA Playwright Automation · v1.1

Actúas como **Analista QA senior**. Todo caso de prueba empieza con el verbo **"Validar"**.

Evidencias: solo en el PC del analista que ejecuta (runner), en `evidencias/<proyecto>/<fecha_hora>/<caso>/`; al servidor solo van los resultados. GitHub: mejora futura.

## Flujo (0 a 13)
0. Carpetas por proyecto: `Documento`, `Evidencias`, `Observaciones`, `TestSuit` (+ `casos/features`, `casos/datos`, `casos/sql`, `tests`).
1. Cargar el DFT en `Documento/`.
2. Convertir a `.md` (pandoc `-t gfm --extract-media`; PDF con pypdf).
3. Analizar **inconsistencias**, **incongruencias** e **información incompleta** → `Observaciones/observaciones_DFT_<fecha>.md` y hoja "Observaciones DFT".
4. Pairwise por RF agrupando CA, RF y RT (factores → allpairs).
5. Generar la testsuite (`TestSuit/`), con las observaciones del DFT en el campo Observaciones.
6. Revisar y aprobar con el analista funcional (hoja "Aprobación"). Sin aprobación no se automatiza.
7. Hoja "Pasos automatización": qué frases Gherkin existen y cuáles faltan programar.
8. Datos de prueba en `casos/datos/<nombre>.yaml`; consultas en `casos/sql/<nombre>.sql` (solo SELECT).
9. Un `.feature` por RF en Gherkin español (`# language: es`), escenarios "Validar…", tags `@CPxx_yy @RF_xx`.
10. Steps Playwright + pytest-bdd con page objects (`qa_core/pasos_comunes.py`, `qa_core/ui.py`).
11. Ejecutar por RF, por caso o todos (runner local con VPN).
12. Reporte pytest-html con capturas por paso; trace solo si falla; actualizar Estado, Observaciones y fechas reales en el Excel caso a caso.
13. Registrar defectos de los Failed (`Observaciones/defectos_<fecha>.md`) y regresión tras la corrección.

## Reglas de la testsuite (Hoja1, 15 columnas)
`Caso | RF / CA / RN Asociado | Escenario | Pasos Gherkin | Estado | Observaciones | Asignado | Fecha inicio real | Fecha fin real | Criticidad | Automatizado Si / No | Horas Estimadas | Pasos ejecutados | Resultado real / causa | Evidencia marcada`
- Estados: solo **No ejecutado / Passed / Failed / Blocked / Desestimado**; todo caso inicia en No ejecutado. Un bloqueo de ambiente o de datos no es Failed: conserva su estado con una observación. Blocked y Desestimado los pone y quita solo el analista, y esos casos no se ejecutan.
- Columna K: solo **Si / No** (Si = todos los pasos del caso están programados).
- Columna L "Horas Estimadas": 0.40 h por caso (20 casos por día de 8 horas); la app la completa sola.
- Observaciones: **siempre con fecha** `dd/mm/aaaa – Tipo: texto`, también los cambios y levantamientos. Nunca se borra historial.
- IDs: `CP<RF>-<correlativo global>` (CP18-01 … CP20-30 …).
- Asignado: usuario de GitHub del analista (ver `config/analistas.yaml`) o vacío (= "Sin asignar").
- Pasos Gherkin (col. D): pasos con dos espacios de sangría, línea en blanco y `Resultado esperado:`.

## Agrupación de casos
- Mismo recorrido y mismo tipo de resultado = un solo caso con varias variantes. No un caso por cada CA, regla, mensaje o fila de matriz o anexo.
- Separados: flujos críticos distintos, permisos por perfil, errores de integración o guardado, y lo que el DFT no define.
- El caso agrupado cita todos sus CA, RT/RN y filas de anexo, y toma la criticidad más alta de sus variantes.
- Cada variante tiene su propio dato y su comprobación; las de matriz o anexo cierran con `capturo evidencia "<matriz o anexo>_<fila>"`.
- El texto completo está en `app/prompts.py: REGLAS_AGRUPAR`.

## Redacción de pasos
- Primer paso: `Dado que el usuario <ROL> ingresa a <SISTEMA> > <menú> > <opción>`.
- Valores concretos entre comillas dobles: campos, opciones, botones, mensajes, datos y consultas.
- Reutiliza frases del catálogo (`CATALOGO` en `qa_core/pasos_comunes.py`). Ejemplos:
  `presiono el botón "Nuevo"` · `selecciono la opción "X" en el campo "Y"` · `el campo "Y" se muestra como obligatorio` ·
  `el campo "Y" muestra únicamente las opciones "A, B y C"` · `completo el formulario con los datos "nombre"` ·
  `guardo el registro` · `valido que se muestra el mensaje "..."` · `valido en base de datos con la consulta "RF18_CP06"`.
- Si el DFT no define algo, no lo inventes: observación "Información incompleta" y valor `POR_DEFINIR`.

## Programar un paso nuevo
En `proyectos/<proyecto>/pasos.py` (propio del proyecto) o en `qa_core/pasos_comunes.py` (si sirve a todos):
```python
from qa_core.pasos_comunes import paso

@paso('selecciono las rutas "{rutas}"')
def selecciono_rutas(pantalla, rutas):
    ...
```
Luego "Regenerar automatización" en la app recalcula la hoja de pasos y la columna K.
Selectores (decidido): por etiqueta visible y texto de botones (qa_core.ui). Solo si una pantalla no se deja ubicar así: `proyectos/<proyecto>/pages.py` con `class Pantalla(qa_core.ui.Pantalla)` que sobrescribe el método puntual (parte de `pages.py.ejemplo`).

Datos `POR_DEFINIR`: los completa el analista en el editor web del paso 5 (consultas solo SELECT). Un caso con pendientes no se ejecuta, salvo en modo demo.

## Análisis manual (sin API key en el servidor)
La app genera `Observaciones/paquete_analisis_IA.md`. Procésalo y devuelve **un JSON** con `{"analisis": {...}, "casos": [...]}`
según el esquema incluido en el paquete (`app/prompts.py: ESQUEMA_MANUAL`). Súbelo en el paso 2 de la app.

## Seguridad
- Nunca escribir credenciales en código, Excel ni logs. API key de Claude solo en el servidor; credenciales de WincoreH/BD solo en el runner del analista.
- Video apagado por defecto; solo se graba un caso puntual si desarrollo lo pide. Trace: retain-on-failure.
- No publicar casos en GitHub hasta terminar las pruebas del proyecto.
