// Pantalla de ingreso y cambio de la contraseña temporal.
{
    const $ = id => document.getElementById(id);
    const error = (id, texto) => { $(id).textContent = texto; $(id).hidden = !texto; };
    async function enviar(url, datos, idError, boton) {
        boton.disabled = true;
        error(idError, '');
        try {
            const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(datos)});
            const j = await r.json().catch(() => ({}));
            if (r.ok) return j;
            error(idError, typeof j.detail === 'string' ? j.detail : 'No se pudo completar la solicitud.');
        } catch {
            error(idError, 'No se pudo conectar con el servidor. Revisa que la app esté abierta.');
        } finally {
            boton.disabled = false;
        }
        return null;
    }

    $('ver').onclick = () => {
        const oculta = $('clave').type === 'password';
        $('clave').type = oculta ? 'text' : 'password';
        $('ver').textContent = oculta ? 'Ocultar' : 'Mostrar';
        $('ver').setAttribute('aria-pressed', String(oculta));
    };
    $('fIngreso').onsubmit = async e => {
        e.preventDefault();
        const faltan = ['usuario', 'clave'].filter(id => {
            const vacio = !$(id).value.trim();
            $(id).setAttribute('aria-invalid', String(vacio));
            return vacio;
        });
        if (faltan.length) { error('error', 'Escribe tu usuario y tu contraseña.'); $(faltan[0]).focus(); return; }
        const r = await enviar('/api/sesion', {usuario: $('usuario').value, clave: $('clave').value}, 'error', e.target.querySelector('.pri'));
        if (!r) return;
        if (!r.temporal) { location.href = '/'; return; }
        $('fIngreso').hidden = true;
        $('fNueva').hidden = false;
        $('titulo').textContent = 'Crea tu contraseña';
        $('nueva').focus();
    };
    $('fNueva').onsubmit = async e => {
        e.preventDefault();
        if ($('nueva').value !== $('repite').value) return error('error2', 'Las contraseñas no coinciden.');
        if (await enviar('/api/sesion/clave', {clave: $('nueva').value}, 'error2', e.target.querySelector('.pri'))) location.href = '/';
    };
}
