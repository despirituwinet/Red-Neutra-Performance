(() => {
    "use strict";
    const $ = id => document.getElementById(id);
    if (!$("githubPanel")) return;
    const clave = valor => String(valor ?? "").normalize("NFD").replace(/\p{M}/gu, "").trim().toLowerCase();
    const opcion = (texto, valor) => new Option(texto, valor);
    const vacio = (select, texto) => select.replaceChildren(opcion(texto, ""));
    const suiteLocal = $("ghExcel");
    const grupoAdjuntas = $("ghExcelAdjuntas");
    const grupoGestion = $("ghExcelGestion");
    const rutaAdjuntas = "/api/github/testsuites-adjuntas";
    const adjuntaSeleccionada = () => suiteLocal.selectedOptions[0]?.dataset.adjunta;
    const cantidadCasos = cantidad => cantidad === 1 ? "1 caso" : cantidad + " casos";
    const organizacion = "WINET-TELECOM";
    const listaHistorias = $("ghHistoriasOpciones");
    const historiasMarcadas = () => Array.from(listaHistorias.querySelectorAll("input:checked"));
    let guardado = false;
    let repos = [];
    let proyectos = [];
    let propietarios = new Map();
    let busquedaProyectos = null;
    let tablero = null;
    let suite = [];
    let nombreSuite = "";
    const archivosPorCaso = new Map();
    let previo = null;
    let ocupado = false;

    async function api(ruta, {method = "GET", body} = {}) {
        const headers = method === "GET" ? {} : {"X-QA-GitHub": "1"};
        if (body !== undefined && !(body instanceof FormData)) {
            headers["Content-Type"] = "application/json";
            body = JSON.stringify(body);
        }
        const r = await fetch(ruta, {method, headers, body, cache: "no-store", redirect: "error"});
        if (!r.ok) {
            const error = await r.json().catch(() => ({}));
            throw new Error(typeof error.detail === "string" ? error.detail : `La solicitud falló (HTTP ${r.status}).`);
        }
        return r.json();
    }

    const repoRuta = () => "/api/github/repositorios/" + $("ghRepo").value.split("/").map(encodeURIComponent).join("/");
    const proyectoRuta = () => repoRuta() + "/proyectos/" + encodeURIComponent($("ghProyecto").value);
    const {mostrar: mostrarReporte, estado: marca} = window.ReporteGitHub;
    const registrar = (id, datos) => mostrarReporte($(id), datos);
    const alcance = () => [$("ghRepo").value, $("ghProyecto").selectedOptions[0]?.text].filter(Boolean).join(" · ");
    const salida = (id, mensaje, estado = "") => {
        const caja = $(id);
        if (caja.classList.contains("gh-resultado")) {
            if (mensaje) {
                registrar(id, {titulo: mensaje, fase: estado === "error" ? "Error" : "En curso",
                    tono: estado === "error" ? "error" : "neutro"});
            } else {
                caja.replaceChildren();
                caja.classList.remove("gh-registro-contraido");
                caja.hidden = true;
            }
            return;
        }
        caja.textContent = mensaje;
        caja.dataset.estado = estado;
        if (caja.tagName === "PRE") caja.hidden = !mensaje;
    };

    async function trabajar(id, mensaje, tarea) {
        if (ocupado) return;
        ocupado = true;
        controles();
        $(id).classList.remove("gh-registro-contraido");
        salida(id, mensaje);
        try {
            await tarea();
        } catch (e) {
            salida(id, e.message, "error");
        } finally {
            ocupado = false;
            controles();
        }
    }

    function controles() {
        $("ghPanel").disabled = ocupado;
        $("ghConectarBtn").disabled = ocupado;
        $("ghEditarToken").disabled = ocupado;
        $("ghBorrarToken").disabled = ocupado;
        $("ghCancelarToken").disabled = ocupado;
        $("ghToken").disabled = ocupado;
        const issues = visibles();
        const casos = issues.some(i => i.caso);
        $("ghProyecto").disabled = $("ghProyecto").options.length < 2;
        $("ghEstructura").disabled = !tablero;
        $("ghEstados").disabled = !tablero || !suite.length;
        $("ghPreparar").disabled = !casos || !suite.length || !$("ghStatusOk").value || !$("ghQaOk").value;
        $("ghAplicar").disabled = !previo?.cambios.length;
        $("ghAuditarEvidencias").disabled = !casos;
        $("ghPublicar").disabled = !casos || !archivosPorCaso.size;
    }

    function limpiarAcciones() {
        previo = null;
        for (const id of ["ghEstructuraSalida", "ghEstadosSalida", "ghCambiosSalida", "ghSubidaSalida", "ghAuditoriaSalida"]) {
            salida(id, "");
        }
    }

    function mostrarRepositorios() {
        const menu = $("ghRepo");
        const elegido = menu.value;
        const consulta = clave($("ghBuscarRepo").value);
        const visibles = repos.filter(nombre => clave(nombre).includes(consulta));
        const grupos = new Map();
        for (const nombre of visibles) {
            const owner = nombre.split("/")[0];
            const id = clave(owner);
            if (!grupos.has(id)) {
                const grupo = document.createElement("optgroup");
                grupo.label = owner;
                grupos.set(id, grupo);
            }
            grupos.get(id).append(opcion(nombre, nombre));
        }
        vacio(menu, visibles.length ? "Selecciona un repositorio" : "Sin repositorios para mostrar");
        const principal = grupos.get(clave(organizacion));
        if (principal) {
            menu.append(principal);
            grupos.delete(clave(organizacion));
        }
        for (const grupo of grupos.values()) menu.append(grupo);
        if (repos.includes(elegido)) {
            if (!visibles.includes(elegido)) menu.append(opcion(elegido + " · seleccionado", elegido));
            menu.value = elegido;
        }
        menu.disabled = !visibles.length && !menu.value;
        const total = repos.length + (repos.length === 1 ? " repositorio disponible" : " repositorios disponibles");
        salida("ghRepoResumen", consulta ? visibles.length + " de " + total : total);
    }

    async function cargarCatalogo() {
        const actual = $("ghRepo").value;
        const parametros = new URLSearchParams({organizacion});
        const catalogo = await api("/api/github/catalogo-repositorios?" + parametros);
        repos = catalogo.repositorios;
        propietarios = new Map(catalogo.organizaciones.map(nombre =>
            [clave(nombre), {nombre, tipo: "organizacion"}]));
        propietarios.set(clave(catalogo.cuenta), {nombre: catalogo.cuenta, tipo: "usuario"});
        $("ghCuenta").textContent = "@" + catalogo.cuenta;
        salida("ghCatalogoAvisos", catalogo.avisos.join("\n"), "aviso");
        mostrarRepositorios();
        if (actual && !$("ghRepo").value) await cargarRepo();
    }

    function opcionProyectos() {
        const repo = clave($("ghRepo").value);
        const lista = proyectos.filter(p => !p.repos.length || p.repos.some(r => clave(r) === repo));
        const menu = lista.length ? lista : proyectos;
        vacio($("ghProyecto"), "Selecciona un proyecto");
        $("ghProyecto").append(...menu.map(p => opcion(`#${p.numero} · ${p.titulo}${p.cerrado ? " (cerrado)" : ""}`, p.numero)));
    }

    async function buscarProyectos() {
        const consulta = clave($("ghBuscarProyecto").value);
        if (!consulta && busquedaProyectos?.sinAcceso) busquedaProyectos = null;
        if (consulta && !busquedaProyectos) {
            const busqueda = {cargando: true, coincidencias: [], sinAcceso: false, errores: 0};
            busquedaProyectos = busqueda;
            mostrarProyectosEncontrados();
            const respuestas = await Promise.allSettled(Array.from(propietarios.values(), async ({nombre, tipo}) => {
                const ruta = "/api/github/proyectos/propietarios/" + encodeURIComponent(nombre);
                const lista = await api(ruta + "?" + new URLSearchParams({tipo}));
                return lista.map(p => ({...p, propietario: nombre}));
            }));
            if (busqueda !== busquedaProyectos) return;
            busqueda.cargando = false;
            busqueda.coincidencias = respuestas.flatMap(r => r.status === "fulfilled" ? r.value : [])
                .sort((a, b) => a.titulo.localeCompare(b.titulo, "es", {numeric: true}));
            busqueda.errores = respuestas.filter(r => r.status === "rejected").length;
            busqueda.sinAcceso = respuestas.length === busqueda.errores;
        }
        mostrarProyectosEncontrados();
    }

    function mostrarProyectosEncontrados() {
        const consulta = clave($("ghBuscarProyecto").value);
        const lista = $("ghProyectosEncontrados");
        lista.replaceChildren();
        let mensaje = "";
        if (consulta && busquedaProyectos) {
            const {cargando, coincidencias, sinAcceso, errores} = busquedaProyectos;
            if (cargando) {
                mensaje = "Buscando proyectos en GitHub…";
            } else if (sinAcceso) {
                mensaje = "No se pudieron consultar los proyectos. Revisa los permisos del token y vuelve a buscar.";
            } else {
                const visibles = coincidencias.filter(p => clave(p.titulo).includes(consulta) ||
                    String(p.numero) === consulta.replace(/^#/, ""));
                const maximo = 12;
                if (visibles.length === 0) mensaje = 'No hay proyectos que coincidan con «' + $("ghBuscarProyecto").value.trim() + '».';
                else if (visibles.length === 1) mensaje = "1 proyecto encontrado.";
                else if (visibles.length <= maximo) mensaje = visibles.length + " proyectos encontrados.";
                else mensaje = "Mostrando " + maximo + " de " + visibles.length + " proyectos. Escribe más para filtrar.";
                if (errores) mensaje += " GitHub dejó algunos catálogos sin consultar.";
                lista.append(...visibles.slice(0, maximo).map(opcionProyectoEncontrado));
            }
        }
        salida("ghBusquedaProyectoEstado", mensaje);
    }

    function opcionProyectoEncontrado(proyecto) {
        const fila = document.createElement("li");
        const titulo = document.createElement("strong");
        titulo.textContent = "#" + proyecto.numero + " · " + proyecto.titulo + (proyecto.cerrado ? " (cerrado)" : "");
        fila.append(titulo);
        const owner = clave(proyecto.propietario);
        const delPropietario = repos.filter(r => clave(r.split("/")[0]) === owner);
        const vinculados = new Set(proyecto.repos.map(clave));
        const repoActual = $("ghRepo").value;
        const opciones = vinculados.size ? delPropietario.filter(r => vinculados.has(clave(r))) :
            delPropietario.includes(repoActual) ? [repoActual] : delPropietario.length === 1 ? delPropietario : [];
        for (const repo of opciones) {
            const boton = document.createElement("button");
            boton.type = "button";
            boton.className = "sec";
            boton.textContent = repo;
            boton.setAttribute("aria-label", "Abrir " + titulo.textContent + " en " + repo);
            boton.onclick = () => abrirProyectoEncontrado(proyecto, repo);
            fila.append(boton);
        }
        if (!opciones.length) {
            const aviso = document.createElement("span");
            aviso.textContent = !vinculados.size && delPropietario.length ?
                "Elige un repositorio de " + proyecto.propietario + " para abrir este proyecto." :
                "Sin repositorios vinculados disponibles para esta cuenta.";
            fila.append(aviso);
        }
        return fila;
    }

    function seleccionarProyecto(proyecto) {
        const menu = $("ghProyecto");
        const numero = String(proyecto.numero);
        if (!Array.from(menu.options).some(o => o.value === numero)) {
            menu.append(opcion("#" + numero + " · " + proyecto.titulo, numero));
        }
        menu.value = numero;
    }

    async function abrirProyectoEncontrado(proyecto, repo) {
        await trabajar("ghEstado", "Cargando el proyecto…", async () => {
            $("ghBuscarProyecto").value = "";
            mostrarProyectosEncontrados();
            if ($("ghRepo").value !== repo) {
                $("ghBuscarRepo").value = "";
                mostrarRepositorios();
                $("ghRepo").value = repo;
                await cargarRepo(proyecto);
            } else {
                seleccionarProyecto(proyecto);
                await cargarTablero();
            }
        });
        if (tablero) $("ghProyecto").focus();
    }

    function ancestros(issue) {
        const historia = issue.padre;
        const feature = historia?.parent;
        return {historia, feature, epica: feature?.parent};
    }

    function grupos(items, nivel) {
        const opciones = new Map();
        for (const item of items) {
            const n = ancestros(item)[nivel];
            if (n) opciones.set(String(n.number), n.title);
        }
        return Array.from(opciones).sort((a, b) => a[1].localeCompare(b[1], "es"));
    }

    function llenarGrupo(select, items, nivel, etiqueta) {
        vacio(select, etiqueta);
        select.append(...grupos(items, nivel).map(([id, nombre]) => opcion("#" + id + " · " + nombre, id)));
    }

    function resumirHistorias() {
        const marcadas = historiasMarcadas();
        let texto = "Todas las User Stories";
        if (marcadas.length === 1) texto = marcadas[0].dataset.titulo;
        if (marcadas.length > 1) texto = marcadas.length + " User Stories seleccionadas";
        $("ghHistoriasResumen").textContent = texto;
    }

    function llenarHistorias(items, elegidas) {
        const opciones = grupos(items, "historia");
        listaHistorias.replaceChildren();
        for (const [id, nombre] of opciones) {
            const etiqueta = document.createElement("label");
            etiqueta.className = "gh-historia";
            const casilla = document.createElement("input");
            casilla.type = "checkbox";
            casilla.value = id;
            casilla.checked = elegidas.has(id);
            casilla.dataset.titulo = nombre;
            const texto = document.createElement("span");
            texto.textContent = nombre;
            etiqueta.append(casilla, texto);
            listaHistorias.append(etiqueta);
        }
        if (!opciones.length) {
            const aviso = document.createElement("p");
            aviso.className = "sub";
            aviso.textContent = "Sin User Stories para este filtro.";
            listaHistorias.append(aviso);
        }
        resumirHistorias();
    }

    const pasa = (issue, nivel, id) => !id || String(ancestros(issue)[nivel]?.number || "") === id;
    function filtros() {
        const todas = tablero?.issues || [];
        const epicaAntes = $("ghEpica").value;
        const featureAntes = $("ghFeature").value;
        const historiasAntes = new Set(historiasMarcadas().map(o => o.value));
        llenarGrupo($("ghEpica"), todas, "epica", "Todas las épicas");
        if (Array.from($("ghEpica").options).some(o => o.value === epicaAntes)) $("ghEpica").value = epicaAntes;
        const porEpica = todas.filter(i => pasa(i, "epica", $("ghEpica").value));
        llenarGrupo($("ghFeature"), porEpica, "feature", "Todas las features");
        if (Array.from($("ghFeature").options).some(o => o.value === featureAntes)) $("ghFeature").value = featureAntes;
        llenarHistorias(porEpica.filter(i => pasa(i, "feature", $("ghFeature").value)), historiasAntes);
        seleccion();
    }

    function visibles() {
        const epica = $("ghEpica").value;
        const feature = $("ghFeature").value;
        const historias = historiasMarcadas().map(o => o.value);
        const buscar = clave($("ghBuscarCaso").value);
        return (tablero?.issues || []).filter(i =>
            pasa(i, "epica", epica) && pasa(i, "feature", feature) &&
            (!historias.length || historias.some(h => pasa(i, "historia", h))) &&
            (!buscar || clave(`#${i.numero} ${i.caso} ${i.titulo}`).includes(buscar)));
    }

    function seleccion() {
        const lista = visibles();
        salida("ghSeleccion", tablero ? `${lista.length} issues · ${lista.filter(i => i.caso).length} casos CP` : "");
        controles();
    }

    async function cargarTablero() {
        tablero = null;
        limpiarAcciones();
        $("ghBuscarCaso").value = "";
        $("ghEpica").replaceChildren();
        $("ghFeature").replaceChildren();
        listaHistorias.replaceChildren();
        $("ghHistorias").open = false;
        vacio($("ghStatusOk"), "Selecciona un Status");
        vacio($("ghQaOk"), "Selecciona un EstadoQA");
        filtros();
        if (!$("ghProyecto").value) {
            salida("ghEstado", "Selecciona un proyecto de GitHub.");
            return;
        }
        tablero = await api(proyectoRuta());
        $("ghStatusOk").append(...tablero.status.map(v => opcion(v, v)));
        $("ghQaOk").append(...tablero.qa.map(v => opcion(v, v)));
        if (tablero.status.includes("Aprobado")) $("ghStatusOk").value = "Aprobado";
        if (tablero.qa.includes("Passed")) $("ghQaOk").value = "Passed";
        filtros();
        salida("ghEstado", tablero.titulo);
    }

    async function cargarRepo(proyecto = null) {
        tablero = null;
        proyectos = [];
        limpiarAcciones();
        vacio($("ghProyecto"), "Selecciona un proyecto");
        controles();
        if (!$("ghRepo").value) {
            await cargarTablero();
            salida("ghEstado", "Selecciona un repositorio.");
            return;
        }
        const datos = await api(repoRuta() + "/contexto");
        proyectos = datos.proyectos;
        opcionProyectos();
        if (proyecto) seleccionarProyecto(proyecto);
        await cargarTablero();
    }

    function usarSuite(casos, nombre) {
        suite = casos;
        nombreSuite = nombre;
        limpiarAcciones();
        $("ghQuitarExcel").hidden = !adjuntaSeleccionada();
    }

    function opcionAdjunta(archivo) {
        const valor = "adjunta:" + archivo.id;
        const existente = Array.from(grupoAdjuntas.children).find(item => item.value === valor);
        if (existente) return existente;
        const item = opcion(archivo.nombre, valor);
        item.dataset.adjunta = archivo.id;
        grupoAdjuntas.append(item);
        grupoAdjuntas.hidden = false;
        return item;
    }

    async function cargarSuite() {
        usarSuite([], "");
        const item = suiteLocal.selectedOptions[0];
        if (!item?.value) {
            salida("ghSuiteEstado", "");
            return;
        }
        const id = adjuntaSeleccionada();
        const ruta = id ? rutaAdjuntas + "/" + encodeURIComponent(id) :
            "/api/github/testsuite/" + encodeURIComponent(item.value);
        usarSuite(await api(ruta), item.dataset.archivo || item.text);
        salida("ghSuiteEstado", nombreSuite + " · " + cantidadCasos(suite.length) + ".");
    }

    async function cargarTestsuites() {
        const [gestion, adjuntas] = await Promise.allSettled([api("/api/proyectos"), api(rutaAdjuntas)]);
        const avisos = [];
        if (gestion.status === "fulfilled") {
            for (const p of gestion.value.filter(p => p.testsuite)) {
                const item = opcion(p.nombre, p.slug);
                item.dataset.archivo = p.testsuite;
                grupoGestion.append(item);
            }
            grupoGestion.hidden = !grupoGestion.children.length;
            const actual = localStorage.getItem("qa_proy");
            if (Array.from(grupoGestion.children).some(item => item.value === actual)) {
                suiteLocal.value = actual;
                try {
                    await cargarSuite();
                } catch (error) {
                    avisos.push(error.message);
                }
            }
        } else {
            avisos.push(gestion.reason.message);
        }
        if (adjuntas.status === "fulfilled") {
            for (const archivo of adjuntas.value) opcionAdjunta(archivo);
        } else {
            avisos.push(adjuntas.reason.message);
        }
        if (avisos.length) salida("ghSuiteEstado", avisos.join(" "), "error");
    }

    function mostrarCredencial(editando = false) {
        $("ghConectado").hidden = !guardado;
        $("ghConectar").hidden = guardado && !editando;
        $("ghEditarToken").hidden = editando;
        $("ghCancelarToken").hidden = !guardado;
        $("ghConectarBtn").textContent = guardado ? "Guardar cambio" : "Guardar y conectar";
        $("ghTokenEtiqueta").textContent = guardado ? "Nuevo token personal de GitHub" : "Token personal de GitHub";
        $("ghToken").value = "";
    }

    function reiniciarPanel() {
        repos = [];
        proyectos = [];
        propietarios = new Map();
        busquedaProyectos = null;
        tablero = null;
        suite = [];
        nombreSuite = "";
        archivosPorCaso.clear();
        limpiarAcciones();
        for (const id of ["ghBuscarRepo", "ghBuscarProyecto", "ghBuscarCaso", "ghExcelArchivo", "ghArchivos"]) $(id).value = "";
        for (const id of ["ghRepo", "ghProyecto", "ghProyectosEncontrados", "ghEpica", "ghFeature", "ghArchivosPorCaso"]) $(id).replaceChildren();
        salida("ghBusquedaProyectoEstado", "");
        listaHistorias.replaceChildren();
        $("ghHistorias").open = false;
        resumirHistorias();
        for (const id of ["ghRepoResumen", "ghCatalogoAvisos", "ghCuenta", "ghSuiteEstado", "ghCantidadArchivos", "ghSeleccion"]) salida(id, "");
        suiteLocal.value = "";
        for (const grupo of [grupoAdjuntas, grupoGestion]) {
            grupo.replaceChildren();
            grupo.hidden = true;
        }
        $("ghQuitarExcel").hidden = true;
        $("ghEstadoToken").textContent = "Token guardado";
        $("ghPanel").hidden = true;
    }

    async function abrirCatalogo() {
        await cargarCatalogo();
        $("ghEstadoToken").textContent = "Conectado";
        $("ghPanel").hidden = false;
        salida("ghEstado", "");
        await cargarTestsuites();
    }

    $("ghConectar").onsubmit = async e => {
        e.preventDefault();
        await trabajar("ghEstado", "Validando el token en GitHub…", async () => {
            const estado = await api("/api/github/credencial", {
                method: "PUT", body: {token: $("ghToken").value.trim()},
            });
            guardado = estado.guardado;
            mostrarCredencial();
            reiniciarPanel();
            await abrirCatalogo();
        });
        if (!$("ghPanel").hidden && !$("ghRepo").disabled) $("ghRepo").focus();
    };

    $("ghEditarToken").onclick = () => {
        mostrarCredencial(true);
        $("ghToken").focus();
    };
    $("ghCancelarToken").onclick = () => {
        mostrarCredencial();
        $("ghEditarToken").focus();
    };
    $("ghBorrarToken").onclick = async () => {
        if (!confirm("¿Borrar el token de GitHub guardado para tu usuario de QA?")) return;
        await trabajar("ghEstado", "Borrando el token de GitHub…", async () => {
            const estado = await api("/api/github/credencial", {method: "DELETE"});
            guardado = estado.guardado;
            reiniciarPanel();
            mostrarCredencial();
            salida("ghEstado", "Token borrado.");
        });
        if (!guardado) $("ghToken").focus();
    };

    $("ghBuscarRepo").oninput = mostrarRepositorios;
    $("ghRepo").onchange = () => {
        mostrarProyectosEncontrados();
        trabajar("ghEstado", "Cargando proyectos…", () => cargarRepo());
    };
    $("ghProyecto").onchange = () => trabajar("ghEstado", "Cargando issues del proyecto…", cargarTablero);
    $("ghBuscarProyecto").oninput = buscarProyectos;
    for (const id of ["ghEpica", "ghFeature"]) $(id).onchange = () => { limpiarAcciones(); filtros(); };
    const selectorHistorias = $("ghHistorias");
    selectorHistorias.onchange = () => { resumirHistorias(); limpiarAcciones(); seleccion(); };
    $("ghBuscarCaso").oninput = () => { limpiarAcciones(); seleccion(); };
    document.addEventListener("click", e => {
        if (selectorHistorias.open && !selectorHistorias.contains(e.target)) selectorHistorias.open = false;
    });
    selectorHistorias.addEventListener("keydown", e => {
        if (e.key !== "Escape" || !selectorHistorias.open) return;
        selectorHistorias.open = false;
        selectorHistorias.querySelector("summary").focus();
    });
    for (const id of ["ghStatusOk", "ghQaOk"]) $(id).onchange = () => { previo = null; salida("ghCambiosSalida", ""); controles(); };
    suiteLocal.onchange = () => trabajar("ghSuiteEstado", "Leyendo testsuite…", cargarSuite);
    $("ghQuitarExcel").onclick = async () => {
        const id = adjuntaSeleccionada();
        if (!id) return;
        const item = suiteLocal.selectedOptions[0];
        if (!confirm("¿Quitar «" + item.text + "» de tus testsuites guardadas?")) return;
        await trabajar("ghSuiteEstado", "Quitando testsuite…", async () => {
            await api(rutaAdjuntas + "/" + encodeURIComponent(id), {method: "DELETE"});
            item.remove();
            grupoAdjuntas.hidden = !grupoAdjuntas.children.length;
            suiteLocal.value = "";
            usarSuite([], "");
            salida("ghSuiteEstado", "Testsuite eliminada de tus archivos guardados.");
        });
        if (!adjuntaSeleccionada()) suiteLocal.focus();
    };
    $("ghExcelArchivo").onchange = e => {
        const archivo = e.target.files[0];
        if (!archivo) return;
        e.target.value = "";
        trabajar("ghSuiteEstado", "Guardando el Excel adjunto…", async () => {
            const body = new FormData();
            body.append("archivo", archivo);
            const guardada = await api(rutaAdjuntas, {method: "POST", body});
            suiteLocal.value = opcionAdjunta(guardada).value;
            usarSuite(guardada.casos, guardada.nombre);
            salida("ghSuiteEstado", guardada.nombre + " · " + cantidadCasos(suite.length) + " · Guardado.");
        });
    };

    $("ghEstructura").onclick = () => {
        $("ghEstructuraSalida").classList.remove("gh-registro-contraido");
        const issues = visibles();
        const resumen = new Map();
        const abiertos = issues.filter(i => i.abierto).length;
        for (const i of issues) {
            const nombre = i.padre ? "#" + i.padre.number + " · " + i.padre.title : "Sin User Story";
            if (!resumen.has(nombre)) resumen.set(nombre, []);
            resumen.get(nombre).push(["#" + i.numero, i.titulo, marca(i.abierto ? "Abierto" : "Cerrado", i.abierto ? "bien" : "neutro")]);
        }
        registrar("ghEstructuraSalida", {
            titulo: "Estructura del tablero", detalle: alcance(),
            metricas: [["Issues", issues.length], ["Casos CP", issues.filter(i => i.caso).length],
                ["Abiertos", abiertos, "bien"], ["Cerrados", issues.length - abiertos]],
            columnas: ["Issue", "Título", "Estado"],
            grupos: Array.from(resumen, ([titulo, filas]) => ({titulo, filas})),
            notas: issues.length ? [] : ["Los filtros actuales no devolvieron issues."],
        });
    };

    $("ghEstados").onclick = () => {
        $("ghEstadosSalida").classList.remove("gh-registro-contraido");
        const issues = visibles();
        const filtro = issues.length !== tablero.issues.length;
        const estado = {
            OK: [$("ghStatusOk").value || "Aprobado", $("ghQaOk").value || "Passed"],
            FALLIDO: ["Desarrollo", "Failed"], PENDIENTE: ["Backlog", "No ejecutado"],
            BLOQUEADO: ["Blocked", "Blocked"], DESESTIMADO: ["", "Desestimado"],
        };
        const porCaso = new Map();
        for (const i of issues.filter(i => i.caso)) porCaso.set(i.caso, [...(porCaso.get(i.caso) || []), i]);
        const filas = [];
        const excel = new Map();
        let coinciden = 0, diferencias = 0, faltan = 0, ambiguos = 0;
        for (const c of suite) {
            excel.set(c.estado, (excel.get(c.estado) || 0) + 1);
            const encontrados = porCaso.get(c.caso) || [];
            if (filtro && !encontrados.length) continue;
            if (encontrados.length !== 1) {
                if (encontrados.length) ambiguos++;
                else faltan++;
                filas.push([c.caso, c.estado, null, null, marca(encontrados.length ? "Ambiguo" : "Sin issue", "aviso"), null]);
                continue;
            }
            const i = encontrados[0];
            const [status, qa] = estado[c.estado] || [];
            const ok = !!qa && (!status || clave(i.valores.status) === clave(status))
                && clave(i.valores.qa) === clave(qa);
            if (ok) coinciden++;
            else diferencias++;
            const esperado = qa ? [status, qa].filter(Boolean).join(" / ") : "Sin equivalencia";
            filas.push([c.caso, c.estado, i.valores.status || "—", i.valores.qa || "—",
                marca(ok ? "Coincide" : "Diferencia", ok ? "bien" : "aviso"), ok ? null : esperado]);
        }
        const dif = diferencias + faltan + ambiguos;
        const totales = Array.from(excel, ([k, n]) => k + ": " + n).join(" · ");
        registrar("ghEstadosSalida", {
            titulo: "Comparación de estados", detalle: alcance(),
            fase: dif ? "Con diferencias" : "Completado", tono: dif ? "aviso" : "bien",
            metricas: [["Coinciden", coinciden, "bien"], ["Diferencias", diferencias, "aviso"],
                ["Sin issue", faltan], ["Ambiguos", ambiguos]],
            notas: ["Excel: " + (nombreSuite || "testsuite seleccionada") + " · " + totales,
                ...(filas.length ? [] : ["No hay casos del Excel para los filtros actuales."])],
            columnas: ["Caso", "Excel", "Status", "EstadoQA", "Resultado", "Esperado"],
            filas,
        });
    };

    function compararCambios(cambios, resultados = null) {
        const prioridad = new Map(["status", "estadoqa", "fecha inicio plan", "fecha fin plan",
            "fecha inicio real", "fecha fin real", "hora planificado"].map((nombre, i) => [nombre, i]));
        const columnas = [...new Set(cambios.map(c => c.campo))].sort((a, b) =>
            (prioridad.get(clave(a)) ?? prioridad.size) - (prioridad.get(clave(b)) ?? prioridad.size)
            || a.localeCompare(b, "es"));
        const porCaso = new Map();
        const confirmaciones = new Map((resultados || []).map(r => [JSON.stringify([r.caso, r.campo]), r]));
        const avisos = [];
        for (const cambio of cambios) {
            const id = JSON.stringify([cambio.numero, cambio.caso]);
            if (!porCaso.has(id)) porCaso.set(id, {caso: cambio.caso, numero: cambio.numero, campos: new Map()});
            const r = confirmaciones.get(JSON.stringify([cambio.caso, cambio.campo]));
            const error = resultados && (!r || r.error);
            const siguiente = error ? marca("Sin confirmar", "error") : cambio.nuevo ?? "Sin valor";
            porCaso.get(id).campos.set(cambio.campo, [cambio.anterior ?? "Sin valor", siguiente]);
            if (error) avisos.push(cambio.caso + " · " + cambio.campo + " · "
                + (r?.error || "GitHub no confirmó el cambio."));
        }
        const casos = Array.from(porCaso.values(), caso => ({
            caso: caso.caso,
            numero: caso.numero,
            antes: columnas.map(campo => caso.campos.get(campo)?.[0]),
            despues: columnas.map(campo => caso.campos.get(campo)?.[1]),
        }));
        return {columnas, casos, avisos};
    }

    $("ghPreparar").onclick = () => trabajar("ghCambiosSalida", "Calculando los cambios…", async () => {
        previo = null;
        const body = {casos: suite, issues: visibles().map(i => i.numero), status: $("ghStatusOk").value, qa: $("ghQaOk").value};
        const vista = await api(proyectoRuta() + "/sincronizar", {method: "POST", body});
        previo = {...vista, body};
        const comparacion = compararCambios(vista.cambios);
        registrar("ghCambiosSalida", {
            titulo: "Vista previa de cambios", fase: "Vista previa", tono: "neutro", detalle: alcance(),
            metricas: [["Casos por actualizar", comparacion.casos.length], ["Campos por actualizar", vista.cambios.length],
                ["Avisos", vista.avisos.length, "aviso"]],
            comparacion, avisos: vista.avisos,
            notas: vista.cambios.length ? ["Los guiones indican campos fuera del cambio en ese caso."]
                : ["Los casos seleccionados no tienen cambios para aplicar."],
        });
    });
    $("ghAplicar").onclick = () => {
        if (!previo || !confirm("¿Aplicar " + previo.cambios.length + " cambios en " + $("ghRepo").value
            + ", proyecto #" + $("ghProyecto").value + "?")) return;
        trabajar("ghCambiosSalida", "Aplicando el plan confirmado…", async () => {
            const {cambios, version, body: datos} = previo;
            previo = null;
            const r = await api(proyectoRuta() + "/sincronizar", {method: "POST", body: {...datos, version}});
            const comparacion = compararCambios(cambios, r.resultados);
            const errores = comparacion.avisos.length;
            registrar("ghCambiosSalida", {
                titulo: "Actualización en GitHub", detalle: alcance(), fase: errores ? "Con errores" : "Completado",
                tono: errores ? "aviso" : "bien",
                metricas: [["Casos revisados", comparacion.casos.length],
                    ["Cambios confirmados", cambios.length - errores, "bien"], ["Sin confirmar", errores, "error"]],
                comparacion, avisos: [...r.avisos, ...comparacion.avisos],
                notas: ["La fila Después muestra los valores confirmados por GitHub."],
            });
            try {
                tablero = await api(proyectoRuta());
                filtros();
            } catch (e) {
                salida("ghEstado", e.message, "error");
            }
        });
    };

    $("ghArchivos").onchange = () => {
        archivosPorCaso.clear();
        const adjuntos = $("ghArchivos").files;
        let total = 0;
        for (const archivo of adjuntos) {
            if (!/\.png$/i.test(archivo.name)) continue;
            const carpetas = archivo.webkitRelativePath.split("/").slice(0, -1);
            const partes = carpetas.map(c => c.match(/^CP[-_\s]?(\d{2})[-_.\s]?(\d{2,5})$/i)).find(Boolean);
            if (!partes) continue;
            const caso = "CP" + partes[1] + "-" + String(Number(partes[2])).padStart(2, "0");
            if (!archivosPorCaso.has(caso)) archivosPorCaso.set(caso, []);
            archivosPorCaso.get(caso).push(archivo);
            total++;
        }
        const porCaso = Array.from(archivosPorCaso).sort(([a], [b]) => a.localeCompare(b, "es", {numeric: true}));
        $("ghArchivosPorCaso").replaceChildren(...porCaso.map(([caso, imagenes]) => {
            const fila = document.createElement("li");
            const codigo = document.createElement("strong");
            codigo.textContent = caso;
            const cantidad = document.createElement("span");
            cantidad.textContent = imagenes.length === 1 ? "1 imagen" : imagenes.length + " imágenes";
            fila.append(codigo, cantidad);
            return fila;
        }));
        const imagenes = total === 1 ? "1 imagen PNG detectada" : total + " imágenes PNG detectadas";
        const casos = porCaso.length === 1 ? "1 caso" : porCaso.length + " casos";
        const resumen = total ? imagenes + " en " + casos + "." :
            adjuntos.length ? "No se encontraron PNG en subcarpetas con códigos de caso." : "";
        salida("ghCantidadArchivos", resumen);
        salida("ghSubidaSalida", "");
        controles();
    };
    $("ghPublicar").onclick = () => {
        const grupos = new Map();
        const destinos = visibles().filter(i => i.caso);
        const omitidos = new Set();
        for (const [caso, imagenes] of archivosPorCaso) {
            const issues = destinos.filter(i => i.caso === caso);
            if (issues.length !== 1) {
                omitidos.add(caso);
                continue;
            }
            grupos.set(issues[0].numero, {caso, archivos: imagenes});
        }
        const filas = Array.from(omitidos, cp => [cp, null, null, marca("Omitido", "aviso"), "Sin issue único en los filtros"]);
        const columnas = ["Caso", "Issue", "PNG", "Resultado", "Detalle"];
        if (!grupos.size) {
            registrar("ghSubidaSalida", {
                titulo: "Publicación de evidencias", fase: "Sin coincidencias", tono: "aviso",
                notas: ["Ninguna carpeta coincide con un issue único dentro de los filtros."],
                columnas, filas,
            });
            return;
        }
        const destino = "Borrador «Evidencias QA»";
        const detalle = alcance() + " · " + destino;
        if (!confirm("¿Publicar en " + $("ghRepo").value + " las evidencias de " + grupos.size
            + " casos y comentar en sus issues?\n" + destino)) return;
        trabajar("ghSubidaSalida", "Publicando evidencias…", async () => {
            let procesados = 0, png = 0, errores = 0;
            for (const [numero, grupo] of grupos) {
                registrar("ghSubidaSalida", {titulo: "Publicando " + grupo.caso, fase: "En curso", tono: "neutro", detalle,
                    metricas: [["Casos revisados", procesados + " / " + grupos.size], ["Con error", errores, "error"]]});
                const body = new FormData();
                body.append("caso", grupo.caso);
                body.append("release_id", "0");
                for (const archivo of grupo.archivos) body.append("archivos", archivo);
                try {
                    const r = await api(repoRuta() + "/issues/" + numero + "/evidencias", {method: "POST", body});
                    png += r.imagenes;
                    filas.push([grupo.caso, "#" + numero, r.imagenes, marca(r.comentario_publicado ? "Publicado" : "Ya existía", "bien"), r.release]);
                } catch (e) {
                    errores++;
                    filas.push([grupo.caso, "#" + numero, null, marca("Error", "error"), e.message]);
                }
                procesados++;
            }
            registrar("ghSubidaSalida", {
                titulo: "Publicación de evidencias", detalle, fase: errores || omitidos.size ? "Con incidencias" : "Completado",
                tono: errores || omitidos.size ? "aviso" : "bien", columnas, filas,
                metricas: [["Casos con evidencia", procesados - errores, "bien"], ["PNG confirmados", png],
                    ["Omitidos", omitidos.size, "aviso"], ["Errores", errores, "error"]],
            });
        });
    };

    $("ghAuditarEvidencias").onclick = () => trabajar("ghAuditoriaSalida", "Consultando evidencias…", async () => {
        const issues = new Map(visibles().filter(i => i.caso).map(i => [i.numero, i]));
        const numeros = Array.from(issues.keys());
        const filas = [], avisos = [];
        let con = 0, sin = 0, errores = 0;
        for (let i = 0; i < numeros.length; i += 12) {
            registrar("ghAuditoriaSalida", {
                titulo: "Revisando evidencias", fase: "En curso", tono: "neutro", detalle: alcance(),
                metricas: [["Issues consultados", filas.length + " / " + numeros.length], ["Con evidencia", con, "bien"]],
            });
            const body = {issues: numeros.slice(i, i + 12)};
            let resultado;
            try {
                resultado = await api(repoRuta() + "/auditar-evidencias", {method: "POST", body});
            } catch (e) {
                avisos.push(e.message);
                break;
            }
            for (const r of resultado) {
                let estado = marca("Sin verificar", "error");
                if (r.evidencia === true) {
                    con++;
                    estado = marca("Con evidencia", "bien");
                } else if (r.evidencia === false) {
                    sin++;
                    estado = marca("Sin evidencia", "aviso");
                } else errores++;
                filas.push([issues.get(r.numero)?.caso, "#" + r.numero, estado, r.error || null]);
            }
        }
        const pendientes = numeros.length - filas.length;
        registrar("ghAuditoriaSalida", {
            titulo: "Auditoría de evidencias", detalle: alcance(), fase: errores || pendientes ? "Revisión parcial" : "Completado",
            tono: errores || pendientes ? "aviso" : "bien",
            columnas: ["Caso", "Issue", "Evidencia", "Detalle"], filas, avisos,
            metricas: [["Con evidencia", con, "bien"], ["Sin evidencia", sin, "aviso"], ["Sin verificar", errores + pendientes, "error"]],
        });
    });
    trabajar("ghEstado", "Consultando el token guardado…", async () => {
        const estado = await api("/api/github/credencial");
        guardado = estado.guardado;
        mostrarCredencial();
        if (guardado) await abrirCatalogo();
        else salida("ghEstado", "");
    });
})();
