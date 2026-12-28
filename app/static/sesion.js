// Quién inició sesión y qué secciones puede usar. El servidor aplica los mismos permisos (app/permisos.py).
const SESION = JSON.parse(document.getElementById('sesion').textContent);
const puede = seccion => SESION.secciones.includes('*') || SESION.secciones.includes(seccion);
document.querySelectorAll('[data-seccion]').forEach(e => { if (!puede(e.dataset.seccion)) e.hidden = true; });
document.getElementById('sesionNombre').textContent = SESION.nombre;
document.getElementById('salir').onclick = async () => { await fetch('/api/sesion', {method: 'DELETE'}); location.href = '/login'; };
