// Panel de proveedores y credenciales de IA.
(function(){
    const $ = id => document.getElementById(id);
    let estado = null, editando = false, ocupado = false;
    const perfilActual = () => estado?.proveedores.find(p => p.proveedor === $("iaProveedor").value);
    const claveNueva = () => $("iaApiKey").value.trim();

    async function peticion(ruta, metodo = "GET", body){
        const respuesta = await fetch(ruta, {
            method: metodo, cache: "no-store",
            ...(body ? {headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {}),
        });
        let data;
        try { data = await respuesta.json(); } catch { data = {}; }
        if (!respuesta.ok || data.ok === false){
            throw new Error(typeof data.detail === "string" ? data.detail : data.mensaje || "No se pudo completar la solicitud.");
        }
        return data;
    }

    function controles(){
        const perfil = perfilActual();
        const tieneClave = !!perfil?.tiene_key;
        const pendiente = perfil && (perfil.proveedor !== estado.proveedor || $("iaModelo").value !== estado.modelo);
        $("iaSeleccion").hidden = !pendiente;
        $("iaSeleccion").textContent = pendiente
            ? `Selección pendiente. Pulsa ${tieneClave ? "Usar esta IA" : "Conectar IA"} para usar este modelo en tus análisis.` : "";
        $("iaProveedor").disabled = !estado || ocupado;
        $("iaModelo").disabled = !perfil || ocupado;
        $("iaApiKey").disabled = ocupado;
        $("iaEditor").hidden = !perfil || !editando;
        $("iaModificar").hidden = !tieneClave;
        $("iaModificar").disabled = ocupado;
        $("iaModificar").textContent = editando ? "Cancelar cambio" : "Modificar API key";
        $("iaModificar").setAttribute("aria-expanded", String(editando));
        $("iaBorrar").hidden = !perfil?.clave_guardada;
        $("iaBorrar").disabled = ocupado;
        $("iaProbar").disabled = ocupado || !(tieneClave || claveNueva());
        $("iaGuardar").disabled = ocupado || !(tieneClave || claveNueva());
        $("iaGuardar").textContent = !tieneClave ? "Conectar IA" : claveNueva() ? "Guardar clave" : "Usar esta IA";
    }

    function mostrarProveedor(){
        const perfil = perfilActual();
        $("iaApiKey").value = "";
        $("iaModelo").replaceChildren(...perfil.modelos.map(m => new Option(m, m, false, m === perfil.modelo)));
        editando = !perfil.tiene_key;
        $("iaApiKey").placeholder = perfil.key_enmascarada || "Pega la clave del proveedor";
        $("iaClaveDetalle").textContent = perfil.caducada
            ? "La clave guardada necesita revisión. Prueba la conexión o pega una nueva."
            : perfil.tiene_key
                ? `Clave configurada · ${perfil.key_enmascarada}. Deja el campo vacío para conservarla.`
                : "Pega la clave de este proveedor para activarlo.";
        controles();
    }

    function mostrarEstado(data, proveedor = data.proveedor){
        estado = data;
        $("iaProveedor").replaceChildren(...estado.proveedores.map(p =>
            new Option(`${p.nombre} · ${p.tiene_key ? "con clave" : "sin clave"}${p.tiene_key && p.proveedor === estado.proveedor ? " · en uso" : ""}`, p.proveedor, false, p.proveedor === proveedor)
        ));
        $("iaEstado").textContent = estado.conectado ? `Activo · ${estado.nombre} · ${estado.modelo}`
            : estado.caducada ? `Revisa la clave de ${estado.nombre}` : "Ningún proveedor con clave activa";
        window.__IA_LISTA__ = estado.conectado;
        document.dispatchEvent(new CustomEvent("ia:estado", {detail: estado.conectado}));
        mostrarProveedor();
    }

    const datos = () => ({
        proveedor: $("iaProveedor").value,
        modelo: $("iaModelo").value,
        api_key: claveNueva(),
    });

    async function operar(mensaje, accion){
        if (ocupado || !estado) return;
        ocupado = true;
        $("iaMsg").textContent = mensaje;
        controles();
        try {
            $("iaMsg").textContent = await accion();
        } catch (e) {
            $("iaMsg").textContent = e.message;
        } finally {
            ocupado = false;
            controles();
        }
    }

    document.addEventListener("DOMContentLoaded", async () => {
        if (!puede("ia")) return;
        controles();
        $("iaProveedor").onchange = () => {
            $("iaMsg").textContent = "";
            mostrarProveedor();
        };
        $("iaModelo").onchange = () => {
            $("iaMsg").textContent = "";
            controles();
        };
        $("iaApiKey").oninput = controles;
        $("iaModificar").onclick = () => {
            editando = !editando;
            if (!editando) $("iaApiKey").value = "";
            controles();
            if (editando) $("iaApiKey").focus();
        };
        $("iaProbar").onclick = () => operar("Probando el modelo seleccionado…", async () => {
            const r = await peticion("/api/ia/probar", "POST", datos());
            return r.mensaje;
        });
        $("iaGuardar").onclick = () => operar(claveNueva() ? "Probando y guardando la clave…" : "Guardando selección…", async () => {
            const r = await peticion("/api/ia/config", "POST", datos());
            mostrarEstado(r.estado);
            return r.mensaje;
        });
        $("iaBorrar").onclick = () => {
            const perfil = perfilActual();
            if (!perfil?.clave_guardada || !confirm(`¿Borrar la clave guardada de ${perfil.nombre}?`)) return;
            operar("Borrando la clave…", async () => {
                const r = await peticion(`/api/ia/config?proveedor=${encodeURIComponent(perfil.proveedor)}`, "DELETE");
                mostrarEstado(r.estado, perfil.proveedor);
                return "Clave guardada eliminada.";
            });
        };
        try {
            mostrarEstado(await peticion("/api/ia/estado"));
        } catch (e) {
            $("iaEstado").textContent = "No se pudo consultar el estado de IA";
            $("iaMsg").textContent = e.message;
            window.__IA_LISTA__ = false;
            document.dispatchEvent(new CustomEvent("ia:estado", {detail: false}));
        }
    });
})();
