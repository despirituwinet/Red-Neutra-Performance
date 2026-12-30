# Guía rápida: prueba local en tu PC (sin servidor)

Para el piloto no hace falta servidor. La app web y el runner corren en el mismo PC, y la app se abre en `http://127.0.0.1:8080`. Solo tú la ves.

## 1. Requisitos (una sola vez)
- Windows con **Python 3.11 o superior** (en el instalador, marca "Add Python to PATH").
- Opcional: **pandoc**, que convierte mejor los .docx. Sin pandoc, la app usa python-docx.
- La **VPN conectada** antes de ejecutar casos.

## 2. Preparar la carpeta
1. Descomprime `qa-automation_gestion_final.zip`, por ejemplo en `C:\QA\qa-automation`.
2. Copia `.env.example` como `.env` y completa **solo** esta línea con el token de prueba de la API de Claude:
   ```
   ANTHROPIC_API_KEY=sk-ant-...
   ```
   - El `.env` no se comparte ni se sube a git. Al terminar el proyecto, borra el token del `.env` y revócalo en la consola de Anthropic.
   - Sin token, la app funciona en **modo manual**: descargas un paquete `.md`, lo procesas en Claude y subes el JSON.
   - No pongas en `.env` el usuario y la clave de la aplicación ni los de la BD. Esos te los pide el runner al iniciar y no se guardan.

## 3. Iniciar
Haz doble clic en `iniciar_prueba_local.bat` o, desde una consola en la carpeta, ejecuta:
```
iniciar_prueba_local.bat Percy
```
- La primera vez instala las dependencias y el navegador de Playwright (tarda unos minutos).
- Se abre una ventana **"QA - app web (no cerrar)"** y el navegador con la app.
- En la consola original, el runner te pide la URL de la aplicación, el usuario y la clave, y los datos de la BD. Luego queda esperando trabajos.

## 4. Probar con tu DFT nuevo
1. Arriba a la derecha, elige tu nombre (Daniel, Priscila o Percy).
2. **Paso 1:** "+ Nuevo proyecto", escribe el nombre y sube el DFT (.docx, .pdf o .md).
3. **Pasos 2 y 3:** espera el procesamiento y descarga la testsuite y el informe de observaciones.
4. **Paso 4:** revisa las observaciones con el analista funcional y aprueba la testsuite.
5. **Paso 5:** usa "Generar automatización" y completa en "Datos de prueba y consultas" los valores POR_DEFINIR.
6. Filtra, marca los casos (solo los que tienen Automatizado = Si) y usa "Ejecutar seleccionados". Confirma el aviso de VPN y credenciales.
   - Recomendado: prueba primero 1 o 2 casos con **Modo demo**, que corre contra una página simulada y no toca el Excel.

## 5. Dónde queda cada cosa
| Qué | Dónde |
|---|---|
| Proyectos, Excel, observaciones | `qa-automation\proyectos\<proyecto>\` |
| Evidencias (capturas, trace de fallos, reporte HTML) | `%USERPROFILE%\qa-runner\evidencias\<proyecto>\<fecha_hora>\<caso>\` |
| Ver un trace | `npx playwright show-trace <archivo>.zip` (desde la carpeta del proyecto) |

## 6. Si algo falla
- **"Excel abierto":** cierra la testsuite en Excel y vuelve a intentar.
- **El caso no cambia de estado y tiene una observación de bloqueo:** revisa la VPN, las credenciales o el dato de prueba; no es un Failed.
- **Una pantalla no se deja ubicar por su etiqueta:** revisa la captura y el trace del paso, y usa `proyectos\<proyecto>\pages.py.ejemplo` (ver README).
- **Para cerrar todo:** cierra la ventana del runner y la ventana "QA - app web".

Más adelante, para usarla entre varios analistas, se instala en un servidor (ver README, "Instalación del servidor"). Cada analista corre entonces solo su runner.
