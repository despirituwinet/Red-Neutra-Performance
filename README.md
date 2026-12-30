# Gestión automatizada QA

App web para que los analistas QA pasen de un **DFT** a una **testsuite aprobada** y a la **ejecución automatizada** con Playwright, sin depender de una IA en particular para operar.

```
Analista ──navegador──▶ Servidor web (FastAPI)            PC del analista (VPN)
                         · sube DFT, convierte a .md        · runner local
                         · análisis con API de Claude  ◀──▶ · Playwright Test + TypeScript
                         · Pairwise, testsuite Excel        · credenciales solo aquí
                         · aprobación, specs, cola       · envía solo resultados
```

## Flujo en la app (5 pasos)
1. **Cargar el DFT** (.docx, .pdf o .md). Al lado puedes subir los documentos adicionales que necesites (anexos en PDF, Excel, Word, imágenes u otros). Si ya tienes testsuite, usa "Ya tengo la testsuite (.xlsx)".
2. **Procesando**: carpetas → DFT → `.md` → observaciones (inconsistencias, incongruencias, información incompleta) → Pairwise → casos → Excel.
3. **Testsuite generada**: descarga del Excel, el `.md` y el informe de observaciones.
4. **Revisar observaciones y aprobar**: cada respuesta o levantamiento queda con fecha; se puede subir el Excel revisado. Sin aprobación no se automatiza.
5. **Automatizar casos**: genera un `.spec.ts` por RF, datos `.yaml`, consultas `.sql` y la hoja "Pasos automatización" (columna K Si/No). Filtra por analista (incluye "Sin asignar"), RF o caso, asigna casos y ejecuta. Antes de ejecutar se muestra el aviso de VPN y credenciales.

## Nueva versión de la documentación
En un proyecto existente, **Subir nueva versión del DFT** acepta un DFT corregido, anexos nuevos o ambos. La v2 parte de la testsuite v1:
- **Sin cambios:** el caso conserva código, estado, asignación, observaciones y automatización.
- **Modificado:** conserva código, asignación e historial, y vuelve a No ejecutado (salvo Blocked o Desestimado, que siguen así).
- **Nuevo:** recibe el siguiente código disponible.
- **Por retirar:** el analista decide si se retira (pasa a la hoja "Casos retirados") o se mantiene. Sin esa decisión no se puede aprobar.

La versión actual está en la raíz de `Documento`, `Observaciones` y `TestSuit`; las anteriores quedan completas en sus subcarpetas `v1`, `v2`…

## Prueba local sin servidor
Ver [GUIA_PRUEBA_LOCAL.md](GUIA_PRUEBA_LOCAL.md): app y runner en el mismo PC con `iniciar_prueba_local.bat <TuNombre>`. La app lee `.env` solo para las variables del servidor (API key, QA_*).

## Instalación del servidor
Requisitos: Python 3.11+, `pandoc` (recomendado para .docx).
```bash
touch .env          # completar en el servidor; no subir a git
export ANTHROPIC_API_KEY=... # o `ant auth login` en el servidor
export QA_RUNNER_TOKEN=un-token-compartido
./iniciar_servidor.sh        # Windows: iniciar_servidor.bat
```
Abrir `http://<servidor>:8080`. Analistas (sus usuarios de GitHub) en `config/analistas.yaml`.
La IA se configura en la pantalla, en **Proveedor de IA**: pega la API key, pulsa **Conectar IA** y elige proveedor y modelo. Se guarda cifrada en `config/ia.json`; la llave se crea sola en `config/ia.key`. Ninguno de los dos se sube a Git. En la nube hace falta Supabase para que la clave sobreviva a un reinicio.

Sin API key la app funciona en **modo manual**: descarga un paquete `.md`, se procesa en Claude (o con la skill) y se sube el JSON.

## Ingreso y permisos
- Los usuarios se crean en la opción **Usuarios** de la app o por consola: `python -m app.acceso <usuario> "<Nombre>" <total|procesos|desarrollo>`.
- Se guardan en `config/usuarios.json`, que no se sube a Git. De cada clave solo se guarda su hash.
- Qué puede usar cada tipo de usuario se define en `app/permisos.py`.
- Un usuario sin acceso total solo ve los proyectos que le asignes: opción **Usuarios**, botón **Proyectos**. Los permisos se guardan en `accesos.json`, dentro de cada proyecto.
- **Eliminar proyecto** (solo acceso total) borra su carpeta, sus ejecuciones y su copia en Supabase. No se puede deshacer.
- La sección 4 está en sus propios archivos: `app/seccion4.py` y `app/static/seccion4.*`.
- Si el runner corre en otro equipo, define el mismo `QA_RUNNER_TOKEN` en el servidor y en ese equipo.
- Publicar siempre con HTTPS.
- Al instalar, crea primero un usuario con acceso `total` por consola: sin usuarios nadie puede entrar.

## Runner local (cada analista, con VPN)
```bat
git clone / copiar esta carpeta en el PC
iniciar_runner.bat http://<servidor>:8080 Percy
```
El runner pide al iniciar la URL de la app, usuario/clave y datos de BD (o los toma de variables de entorno). **No se guardan ni se envían al servidor.** Queda esperando los trabajos que el analista lanza desde la web, ejecuta y devuelve al servidor solo el resultado de cada caso (estado, pasos, causa), que actualiza el Excel.

**Evidencias (decidido 11-dic): se quedan solo en el PC del analista**, en `<carpeta del runner>/evidencias/<proyecto>/<AAAA-MM-DD_HHMM>/<caso>/` (capturas de evidencias, trazas de los fallos y reporte HTML). La columna Evidencia del Excel indica en qué PC y carpeta están. Subirlas a GitHub será una mejora posterior.

Si el servidor algún día tiene red directa a la aplicación, se puede activar `QA_EJECUCION_SERVIDOR=1`; en ese modo las evidencias sí quedan en el servidor.

## Estructura
```
app/            servidor web (pipeline, Excel, aprobación, automatización, cola)
app/static/     interfaz (una sola página)
qa_core/        biblioteca de pasos, Page Objects y fixtures de Playwright Test, mock de demo
runner/         runner local y núcleo de ejecución
config/         analistas
proyectos/<p>/  Documento, Evidencias, Observaciones, TestSuit, casos/{playwright,datos,sql}
.claude/skills/qa-playwright-automation/   reglas del flujo para asistentes de IA
```

## Reglas que aplica la app
- Casos "Validar…", Gherkin en español, IDs `CP<RF>-<n>`.
- Estados No ejecutado (inicial) / Passed / Failed / Blocked / Desestimado (los anteriores PASS, FAIL y PENDIENTE se convierten solos; la app actualiza los tres primeros; Blocked y Desestimado los pone y quita solo el analista, y esos casos no se ejecutan); columna K solo Si/No; columna L "Horas Estimadas" = 0.40 h por caso (20 casos por día de 8 horas); Observaciones siempre con fecha.
- Un error de conexión, credenciales o dato `POR_DEFINIR` no cambia el estado del caso: el motivo queda en Observaciones y el analista decide si pasa a Blocked.
- La grabación para el reporte de Playwright está activada por defecto en el panel y se puede desactivar. Trace solo si falla y capturas en pasos de evidencia y ante fallos.
- El modo demo ejecuta contra la página simulada y **no** modifica el Excel.

## Datos de prueba y consultas (paso 5)
Al generar la automatización, cada dato (`casos/datos/*.yaml`) y consulta (`casos/sql/*.sql`) que el DFT no define queda con `POR_DEFINIR`. En el paso 5, la sección **Datos de prueba y consultas** muestra cada uno con los casos que lo usan:
- Dato: identificador (texto que ubica el registro en la grilla), consulta opcional que verifica que existe, y campos (etiqueta en pantalla y valor).
- Consulta: esquema, resultado esperado (`>=1`, `==0`, `==N`), valor para el modo demo y SQL. Solo se aceptan consultas de lectura (SELECT/WITH).
Un caso con datos o consultas pendientes no se puede seleccionar ni ejecutar (el servidor también lo rechaza), salvo en modo demo. Regenerar la automatización no sobrescribe lo que ya completaron.

## Programar pasos nuevos
Ver la hoja "Pasos automatización" (frases "Nuevo: por programar") y la skill (`.claude/skills/qa-playwright-automation/SKILL.md`, sección "Programar un paso nuevo"). Después, "Regenerar automatización".

## Conocimiento reutilizable por proyecto
Cada proyecto puede guardar en `casos/conocimiento.json` lo que ya se descubrió: selectores, alias, particularidades del menú, tablas/columnas e IDs de BD. La utilidad `qa_core.conocimiento.Conocimiento` lo lee y escribe:

```python
from qa_core.conocimiento import Conocimiento

k = Conocimiento(settings.proyecto_dir)
boton = k.obtener("web.controles.Vista.boton", "Vista por cliente")
k.recordar("web.controles.Vista.boton", "Vista por cliente")
k.guardar()
```

Al iniciar un caso o una sesión de automatización se intenta primero el conocimiento guardado; solo si no está o falla se explora la web/BD, y lo descubierto se agrega al archivo. El archivo se incluye en el paquete del runner porque vive bajo `casos/`. **No guardar allí credenciales, cookies, tokens ni resultados dinámicos como verdad** (conteos, PASS/FAIL): esos se calculan en cada ejecución.

## Primera corrida contra el ambiente real
Los selectores son genéricos (etiquetas visibles, texto de botones). En la primera corrida revisa capturas y trace; si una pantalla no se deja ubicar por su etiqueta, edita `casos/playwright/pages/ProyectoPage.ts` y sobrescribe el método que necesites (por ejemplo `campo` o `ventana`). El resto sigue usando la biblioteca común.

## Fichas Word por caso aprobado
Al terminar un caso en **Passed** y en ambiente real, la app genera una ficha Word en:

`Documentacion/Casos de prueba/<ID del caso>.docx`

Por ejemplo, `CP19-56.docx`. La ficha toma el escenario, pasos, resultado esperado y referencias de la testsuite (con el `.feature` como respaldo) y muestra el formato de caso de prueba: título, bloque, tabla de campos, pasos y estado Passed. Si un caso deja de estar en PASS, su ficha anterior se elimina. En modo demo no se generan fichas.

Las fichas incluyen el campo **Pasos ejecutados** con ✓/✗ por paso. Para un fallo se puede generar una ficha de evidencia con estado Failed (el paso fallido se marca en rojo) sin colocarla en la carpeta de aprobados.

### Automatización con Playwright Test y TypeScript

En **Automatizar casos de prueba**, pulsa
**Generar automatización**. Los archivos quedan en el proyecto, bajo
`casos/playwright/`, con specs por RF en `specs/`, objetos de página
en `pages/` y fixtures en `fixtures/`. Para adaptar selectores, edita
`pages/ProyectoPage.ts`. El generador conserva ese archivo.

En el equipo que ejecuta el runner, instala las dependencias desde la raíz del repositorio:

```bash
npm ci
npx playwright install chromium
```

Arranca el runner local con el comando que muestra el panel. Si ya estaba abierto,
reinícialo para cargar el soporte de TypeScript. Puedes usar **Ejecutar
seleccionados** tanto en modo demo como con las credenciales de la app. Al terminar,
**Ver reporte** muestra los resultados y los enlaces a las evidencias que se hayan
generado. Los proyectos antiguos generan sus specs al volver a automatizar o al
solicitar su siguiente ejecución. Los pasos personalizados que aún no se han
portado aparecen como pendientes.
