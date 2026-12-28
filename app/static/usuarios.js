// Opción Usuarios: crear cuentas, dar una contraseña temporal y activar o desactivar.
{
    const $ = id => document.getElementById(id);
    let datos = {roles: {}, usuarios: []};
    async function pedir(url, cuerpo) {
        $('usuErr').textContent = '';
        try {
            const r = await fetch(url, cuerpo ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(cuerpo)} : {});
            if (r.status === 401) { location.href = '/login'; return null; }
            const j = await r.json();
            if (r.ok) return j;
            $('usuErr').textContent = typeof j.detail === 'string' ? j.detail : 'No se pudo completar la solicitud.';
        } catch {
            $('usuErr').textContent = 'No se pudo conectar con el servidor.';
        }
        return null;
    }
    function mostrarTemporal(r) {
        $('usuTemp').hidden = !r.temporal;
        if (!r.temporal) return;
        const code = document.createElement('code');
        code.textContent = r.temporal;
        $('usuTemp').replaceChildren(`Contraseña temporal de ${r.usuario}: `, code, '. Se muestra una sola vez y deberá cambiarla al entrar.');
    }
    const celda = (tr, titulo, contenido) => { const td = tr.insertCell(); td.dataset.l = titulo; td.append(contenido); };
    function pintar() {
        $('usuTb').replaceChildren();
        datos.usuarios.forEach(u => {
            const tr = $('usuTb').insertRow();
            const [clase, estado] = !u.activo ? ['no', 'Inactivo'] : u.temporal ? ['pend', 'Clave temporal'] : ['okp', 'Activo'];
            const pill = document.createElement('span'); pill.className = 'pill ' + clase; pill.textContent = estado;
            const acc = document.createElement('div'); acc.className = 'usu-acc';
            const boton = (texto, accion) => {
                const b = document.createElement('button'); b.type = 'button'; b.textContent = texto;
                b.onclick = async () => {
                    b.disabled = true;
                    const r = await pedir(`/api/usuarios/${encodeURIComponent(u.usuario)}`, {accion});
                    if (r) { mostrarTemporal(r); await cargar(); } else b.disabled = false;
                };
                acc.append(b);
            };
            if (u.usuario === SESION.usuario) acc.append('Tu usuario');
            else {
                if (u.activo) boton('Nueva contraseña', 'clave');
                boton(u.activo ? 'Desactivar' : 'Activar', u.activo ? 'desactivar' : 'activar');
            }
            celda(tr, 'Usuario', u.usuario); celda(tr, 'Nombre', u.nombre); celda(tr, 'Acceso', datos.roles[u.rol] || u.rol);
            celda(tr, 'Estado', pill); celda(tr, 'Acciones', acc);
        });
    }
    async function cargar() { const r = await pedir('/api/usuarios'); if (r) { datos = r; pintar(); } }
    const cerrar = () => { $('usu').classList.remove('on'); $('usuTemp').hidden = true; $('usuTemp').textContent = ''; $('usuariosBtn').focus(); };
    $('usuariosBtn').onclick = async () => {
        $('usuTemp').hidden = true;
        $('usu').classList.add('on');
        await cargar();
        $('usuForm').rol.replaceChildren(...Object.entries(datos.roles).map(([k, v]) => new Option(v, k)));
        $('usuForm').nombre.focus();
    };
    $('usuX').onclick = cerrar;
    $('usu').addEventListener('keydown', e => { if (e.key === 'Escape') cerrar(); });
    $('usuForm').onsubmit = async e => {
        e.preventDefault();
        const f = e.target, r = await pedir('/api/usuarios', {usuario: f.usuario.value, nombre: f.nombre.value, rol: f.rol.value});
        if (r) { mostrarTemporal(r); f.reset(); await cargar(); }
    };
}
