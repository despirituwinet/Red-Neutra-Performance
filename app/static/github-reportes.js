(() => {
    "use strict";

    function elemento(etiqueta, texto, clase) {
        const nodo = document.createElement(etiqueta);
        if (texto != null) nodo.textContent = texto;
        if (clase) nodo.className = clase;
        return nodo;
    }

    function estado(texto, tono) {
        return {texto, tono};
    }

    function etiqueta(texto, tono) {
        const nodo = elemento("span", texto, "gh-registro-etiqueta");
        nodo.dataset.tono = tono || "neutro";
        return nodo;
    }

    function celda(fila, valor) {
        const td = fila.insertCell();
        if (valor && typeof valor === "object") td.append(etiqueta(valor.texto, valor.tono));
        else td.textContent = valor ?? "—";
        return td;
    }

    function tabla(columnas, completar) {
        const zona = elemento("div", null, "gh-registro-scroll");
        zona.tabIndex = 0;
        zona.setAttribute("role", "region");
        zona.setAttribute("aria-label", "Detalle del registro");
        const datos = elemento("table");
        const cabecera = datos.createTHead().insertRow();
        for (const columna of columnas) {
            const th = elemento("th", columna);
            th.scope = "col";
            cabecera.append(th);
        }
        completar(datos);
        zona.append(datos);
        return zona;
    }

    function tablaFilas(columnas, filas) {
        return tabla(columnas, datos => {
            const cuerpo = datos.createTBody();
            for (const fila of filas) {
                const tr = cuerpo.insertRow();
                for (const valor of fila) celda(tr, valor);
            }
        });
    }

    function tablaComparacion({columnas, casos}) {
        return tabla(["Caso", "Issue", "Momento", ...columnas], datos => {
            datos.className = "gh-comparacion";
            for (const caso of casos) {
                const grupo = datos.createTBody();
                const antes = grupo.insertRow();
                const identificador = elemento("th", caso.caso);
                identificador.scope = "rowgroup";
                identificador.rowSpan = 2;
                antes.append(identificador);
                celda(antes, "#" + caso.numero).rowSpan = 2;
                const despues = grupo.insertRow();
                despues.className = "gh-comparacion-despues";
                for (const [fila, etiquetaFila, valores] of [[antes, "Antes", caso.antes], [despues, "Después", caso.despues]]) {
                    const momento = elemento("th", etiquetaFila);
                    momento.scope = "row";
                    fila.append(momento);
                    for (const valor of valores) celda(fila, valor);
                }
            }
        });
    }

    function controlExpansion(log, cuerpo) {
        const boton = elemento("button", null, "gh-registro-toggle");
        boton.type = "button";
        cuerpo.id = log.id + "Contenido";
        boton.setAttribute("aria-controls", cuerpo.id);
        const actualizar = () => {
            const contraido = log.classList.contains("gh-registro-contraido");
            cuerpo.hidden = contraido;
            boton.textContent = contraido ? "Expandir" : "Contraer";
            boton.setAttribute("aria-expanded", String(!contraido));
        };
        boton.onclick = () => {
            log.classList.toggle("gh-registro-contraido");
            actualizar();
        };
        actualizar();
        return boton;
    }

    function mostrar(log, {titulo, fase = "Completado", tono = "bien", detalle = "",
        metricas = [], columnas = [], filas = [], grupos = [], notas = [], avisos = [], comparacion}) {
        const cabecera = elemento("div", null, "gh-registro-cabecera");
        const tituloLog = elemento("strong", titulo);
        tituloLog.setAttribute("role", "status");
        const acciones = elemento("div", null, "gh-registro-acciones");
        acciones.append(etiqueta(fase, tono));
        cabecera.append(tituloLog, acciones);
        const cuerpo = elemento("div", null, "gh-registro-cuerpo");
        if (detalle) cuerpo.append(elemento("p", detalle, "gh-registro-detalle"));
        if (metricas.length) {
            const resumen = elemento("dl", null, "gh-registro-metricas");
            for (const [concepto, cantidad, estilo] of metricas) {
                const dato = elemento("div");
                dato.dataset.tono = estilo || "neutro";
                dato.append(elemento("dt", concepto), elemento("dd", cantidad));
                resumen.append(dato);
            }
            cuerpo.append(resumen);
        }
        for (const nota of notas) cuerpo.append(elemento("p", nota, "gh-registro-detalle"));
        if (avisos.length) {
            const lista = elemento("ul", null, "gh-registro-avisos");
            for (const aviso of avisos) lista.append(elemento("li", aviso));
            cuerpo.append(lista);
        }
        if (filas.length) cuerpo.append(tablaFilas(columnas, filas));
        if (comparacion?.casos.length) cuerpo.append(tablaComparacion(comparacion));
        for (const grupo of grupos) {
            const bloque = elemento("details", null, "gh-registro-grupo");
            const resumen = elemento("summary", grupo.titulo);
            resumen.append(etiqueta(grupo.filas.length + " issues", "neutro"));
            bloque.append(resumen, tablaFilas(columnas, grupo.filas));
            cuerpo.append(bloque);
        }
        log.replaceChildren(cabecera);
        if (cuerpo.childElementCount) {
            acciones.append(controlExpansion(log, cuerpo));
            log.append(cuerpo);
        }
        log.hidden = false;
    }

    window.ReporteGitHub = {mostrar, estado};
})();
