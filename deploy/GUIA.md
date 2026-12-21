# Desplegar QA Automation en una VM gratuita

El paquete instala FastAPI y la interfaz web en la misma VM. El servicio arranca con Linux. Los proyectos, los resultados y la configuración quedan en `/var/lib/qa-automation`. El acceso desde una laptop se hace por un túnel SSH autenticado. La web escucha únicamente en `127.0.0.1:8000` dentro de la VM.

## 1. Preparar la VM

En Oracle Cloud Free Tier, crea una VM Ubuntu **24.04**, con el perfil `VM.Standard.A1.Flex` marcado **Always Free**, **1 OCPU** y **6 GB de RAM**. Usa la región principal de la cuenta y el disco de arranque incluido. Adjunta tu clave pública SSH. Configura la red para recibir SSH en el puerto TCP 22 desde las IP permitidas. Reserva el puerto 8000 para el tráfico local de la VM.

Oracle puede tener cupos agotados o recuperar instancias inactivas. Conserva respaldos de `/var/lib/qa-automation` y `/etc/qa-automation/app.env` en almacenamiento privado. Mantener la clave de cifrado permite recuperar la configuración guardada de IA. [Recursos Always Free de Oracle](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)

## 2. Instalar el paquete

En PowerShell, sustituye `IP_PUBLICA_VM` por la IP de la instancia. Usa la clave de administrador de la VM y verifica la huella de su servidor SSH en Oracle antes de aceptar la primera conexión.

```powershell
scp .\output\deploy\qa-automation-servidor.zip ubuntu@IP_PUBLICA_VM:~/qa-automation-servidor.zip
ssh ubuntu@IP_PUBLICA_VM
```

En Ubuntu:

```bash
sudo apt-get update
sudo apt-get install -y unzip
unzip qa-automation-servidor.zip -d qa-deploy
cd qa-deploy
sudo bash deploy/instalar-qa.sh
systemctl status qa-automation --no-pager
```

El servidor empieza con una lista de proyectos vacía. Los nombres del selector se editan en `/var/lib/qa-automation/config/analistas.yaml`. Puedes importar una testsuite o un DFT autorizado desde la interfaz. Para conservar el costo de IA en cero, puedes usar el flujo de análisis manual. El panel del servidor permite configurar una clave de OpenAI si quieres usar la API.

## 3. Dar acceso a tu amigo

Tu amigo genera su propia clave y te entrega el archivo `.pub` por un canal conocido. En PowerShell puede ejecutar:

```powershell
ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\qa-app"
```

Sube `qa-app.pub` a la cuenta administradora de la VM y autorízala. Usa un nombre corto que identifique al colaborador:

```bash
sudo bash deploy/autorizar-colaborador.sh amigo ~/qa-app.pub
```

La clave le permite llegar al puerto de la app. La cuenta de túnel carece de una sesión de consola y de permisos de administrador en la VM. Cada persona autorizada en el túnel puede operar la interfaz de QA, incluida la configuración de IA. [Opciones de claves autorizadas en OpenSSH](https://man.openbsd.org/sshd.8#AUTHORIZED_KEYS_FILE_FORMAT)

Tu amigo ejecuta este comando en su laptop y abre **http://127.0.0.1:18000** mientras el comando siga conectado:

```powershell
ssh -i "$env:USERPROFILE\.ssh\qa-app" -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18000:127.0.0.1:8000 qa-acceso-amigo@IP_PUBLICA_VM
```

Tú puedes abrir el mismo túnel con tu usuario `ubuntu` y tu propia clave. Para anular el acceso de tu amigo, el administrador puede eliminar su clave autorizada y cerrar sus sesiones SSH activas.

## 4. Ejecutar pruebas de WincoreH

Para una prueba real, tu amigo conecta la VPN de WincoreH e inicia el runner en su laptop. En la copia local del código instala las dependencias una vez:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

En una consola de PowerShell 7, puede introducir la configuración de su entorno así:

```powershell
$env:QA_RUNNER_TOKEN = Read-Host 'Token del servidor QA' -MaskInput
$env:BASE_URL = Read-Host 'URL de WincoreH'
$env:APP_USER = Read-Host 'Usuario de WincoreH'
$env:APP_PASSWORD = Read-Host 'Contraseña de WincoreH' -MaskInput
.\.venv\Scripts\python.exe -m runner.runner_local --servidor http://127.0.0.1:18000 --analista 'Analista 2'
```

Usa el mismo nombre de analista en el runner y en el selector de la interfaz. Cuando un caso requiere consultas, configura además `DB_HOST`, `DB_PORT`, `DB_USER` y `DB_PASSWORD` en la consola del runner. El administrador encuentra el valor de `QA_RUNNER_TOKEN` en `/etc/qa-automation/app.env` y lo entrega por el canal privado del equipo. Las credenciales de WincoreH y de la BD permanecen en el runner. Antes de importar DFT, bases de datos o evidencias del trabajo, usa el alojamiento autorizado por tu organización.
