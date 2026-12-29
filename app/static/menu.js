// Menú superior: marca la sección visible y se pliega en tablet y móvil.
{
    const menu = document.getElementById('menu'), boton = document.getElementById('menuBtn');
    const enlaces = [...menu.querySelectorAll('a[href^="#"]:not([hidden])')], seccion = a => document.querySelector(a.getAttribute('href'));
    if (location.hash === '#githubPanel' && menu.querySelector('a[href="/github"]:not([hidden])')) {
        location.replace('/github');
    }
    const abrir = si => { menu.classList.toggle('abierto', si); boton.setAttribute('aria-expanded', String(si)); };
    boton.onclick = () => abrir(!menu.classList.contains('abierto'));
    menu.addEventListener('click', e => { if (e.target.closest('a,button')) abrir(false); });
    const marcar = () => {
        if (!enlaces.length) return;
        const alFinal = innerHeight + scrollY >= document.documentElement.scrollHeight - 2;
        const visibles = enlaces.filter(a => seccion(a).getBoundingClientRect().top < 140);
        const actual = alFinal ? enlaces.at(-1) : visibles.at(-1) || enlaces[0];
        enlaces.forEach(a => {
            a.classList.toggle('activa', a === actual);
            const apagada = seccion(a).classList.contains('off');
            a.classList.toggle('no', apagada);
            apagada ? a.setAttribute('aria-disabled', 'true') : a.removeAttribute('aria-disabled');
        });
    };
    addEventListener('scroll', marcar, {passive: true});
    new MutationObserver(marcar).observe(document.querySelector('main'), {subtree: true, attributes: true, attributeFilter: ['class']});
    marcar();
}
