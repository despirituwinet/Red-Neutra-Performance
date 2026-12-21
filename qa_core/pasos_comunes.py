"""Biblioteca de pasos Gherkin en español reutilizables entre proyectos.

Cada paso se declara con @paso("frase con {parametros}"): queda registrado en CATALOGO
(la app lo usa para llenar la hoja "Pasos automatización" y la columna "Automatizado Si / No")
y como step de pytest-bdd válido para Dado / Cuando / Entonces / Y.

Para pasos propios de un proyecto: proyectos/<proyecto>/pasos.py con el mismo decorador.
"""
from __future__ import annotations

import re
import time

import pytest
from playwright.sync_api import expect
from pytest_bdd import parsers, step

from qa_core import datos
from qa_core.ui import Pantalla, lista, normalizar

CATALOGO: list[dict] = []   # [{"patron": str, "origen": módulo}]


def paso(patron: str):
    """Registra la frase en el catálogo y como step de pytest-bdd (cualquier tipo)."""
    def deco(func):
        CATALOGO.append({"patron": patron, "origen": func.__module__, "funcion": func.__name__})
        return step(parsers.parse(patron), stacklevel=2)(func)
    return deco


# ---------------------------------------------------------------- fixtures
@pytest.fixture
def pantalla(page, settings, request):
    clase = getattr(request.module, "Pantalla", None) or Pantalla
    return clase(page, settings)


@pytest.fixture
def memoria():
    """Valores compartidos entre pasos de un mismo escenario."""
    return {}


# ---------------------------------------------------------------- navegación
@paso("que el usuario {rol} ingresa a {ruta}")
def ingresar_a(pantalla, ruta):
    pantalla.ingresar([s.strip() for s in ruta.split(">") if s.strip()])


@paso('ingreso al módulo "{modulo}"')
def ingreso_modulo(pantalla, modulo):
    pantalla.ingresar([s.strip() for s in modulo.split(">") if s.strip()])


# ---------------------------------------------------------------- acciones
@paso('presiono el botón "{boton}"')
def presiono_boton(pantalla, boton):
    pantalla.boton(boton).click()


@paso('presiono el botón "{boton}" del panel')
def presiono_boton_panel(pantalla, boton):
    pantalla.boton(boton).click()


@paso('selecciono la opción "{opcion}" en el campo "{campo}"')
def selecciono_opcion(pantalla, opcion, campo):
    pantalla.seleccionar(campo, opcion)


@paso('selecciono la opción "{opcion}" en el botón desplegable "{campo}"')
def selecciono_desplegable(pantalla, opcion, campo):
    pantalla.seleccionar(campo, opcion)


@paso('selecciono una opción distinta de "{opcion}" en el campo "{campo}"')
def selecciono_distinta(pantalla, memoria, opcion, campo):
    memoria["opcion_elegida"] = pantalla.seleccionar_distinta(campo, opcion)


@paso('ingreso "{valor}" en el campo "{campo}"')
def ingreso_valor(pantalla, valor, campo):
    pantalla.ingresar_valor(campo, valor)


@paso('despliego el campo "{campo}"')
def despliego(pantalla, memoria, campo):
    expect(pantalla.campo(campo)).to_be_visible()
    memoria["campo_desplegado"] = campo


@paso('completo el formulario con los datos "{nombre}"')
def completo_formulario(pantalla, settings, nombre):
    for campo, valor in datos.cargar_dato(settings.proyecto_dir, nombre).items():
        ctl = pantalla.campo(campo)
        if (ctl.evaluate("e => e.tagName") or "").upper() == "SELECT":
            pantalla.seleccionar(campo, str(valor))
        else:
            ctl.fill(str(valor))


@paso('filtro por "{campo}" con el valor "{valor}"')
def filtro(pantalla, campo, valor):
    ctl = pantalla.campo(campo)
    if (ctl.evaluate("e => e.tagName") or "").upper() == "SELECT":
        pantalla.seleccionar(campo, valor)
    else:
        ctl.fill(valor)
    pantalla.boton("Buscar|Filtrar|Consultar").click()


@paso("guardo el registro")
def guardo(pantalla):
    pantalla.boton("Guardar|Grabar|Registrar").click()


@paso("confirmo la operación")
def confirmo(pantalla):
    pantalla.boton("Aceptar|Sí|Si|Confirmar|OK").click()


@paso("cancelo la operación")
def cancelo(pantalla):
    pantalla.boton("Cancelar|No").click()


@paso('reconsulto el registro y capturo evidencia "{nombre}"')
def reconsulto(pantalla, evidencia, nombre):
    pantalla.boton("Buscar|Consultar").click()
    pantalla.page.wait_for_load_state()
    evidencia.captura(nombre)


@paso('capturo evidencia "{nombre}"')
def capturo_evidencia(evidencia, nombre):
    evidencia.captura(nombre)


# ---------------------------------------------------------------- validaciones de campos
@paso('el campo "{campo}" se muestra')
def campo_se_muestra(pantalla, campo):
    expect(pantalla.campo(campo)).to_be_visible()


@paso('el campo "{campo}" no se muestra')
def campo_no_se_muestra(pantalla, campo):
    assert not pantalla.campo_visible(campo), f'El campo "{campo}" se muestra y no debería'


@paso('los campos "{campos}" no se muestran')
def campos_no_se_muestran(pantalla, campos):
    visibles = [c for c in lista(campos) if pantalla.campo_visible(c)]
    assert not visibles, f"Se muestran y no deberían: {', '.join(visibles)}"


@paso('el campo "{campo}" se muestra como obligatorio')
def campo_obligatorio(pantalla, campo):
    expect(pantalla.campo(campo)).to_be_visible()
    assert pantalla.es_obligatorio(campo), f'El campo "{campo}" no se muestra como obligatorio'


@paso('los campos "{campos}" se muestran como obligatorios')
def campos_obligatorios(pantalla, campos):
    no = [c for c in lista(campos) if not pantalla.es_obligatorio(c)]
    assert not no, f"No se muestran como obligatorios: {', '.join(no)}"


@paso('el campo "{campo}" muestra únicamente las opciones "{opciones}"')
def solo_opciones(pantalla, campo, opciones):
    reales = pantalla.opciones(campo)
    esperadas = lista(opciones)
    assert sorted(map(normalizar, reales)) == sorted(map(normalizar, esperadas)), (
        f'"{campo}" muestra {reales or "ninguna opción"}; se esperaba únicamente {esperadas}')


@paso('el campo "{campo}" muestra únicamente las opciones del dato "{nombre}"')
def solo_opciones_dato(pantalla, settings, campo, nombre):
    esperadas = datos.cargar_dato(settings.proyecto_dir, nombre).get(campo)
    esperadas = esperadas if isinstance(esperadas, list) else lista(str(esperadas))
    solo_opciones(pantalla, campo, ", ".join(esperadas))


@paso('el campo "{campo}" contiene las opciones "{opciones}"')
def contiene_opciones(pantalla, campo, opciones):
    reales = {normalizar(o) for o in pantalla.opciones(campo)}
    faltan = [o for o in lista(opciones) if normalizar(o) not in reales]
    assert not faltan, f'"{campo}" no contiene: {", ".join(faltan)}'


@paso('el campo "{campo}" no contiene las opciones "{opciones}"')
def no_contiene_opciones(pantalla, campo, opciones):
    reales = {normalizar(o) for o in pantalla.opciones(campo)}
    sobran = [o for o in lista(opciones) if normalizar(o) in reales]
    assert not sobran, f'"{campo}" contiene y no debería: {", ".join(sobran)}'


@paso('el campo "{campo}" muestra el valor "{valor}"')
def muestra_valor(pantalla, campo, valor):
    real = pantalla.valor(campo)
    assert normalizar(real) == normalizar(valor), f'"{campo}" muestra "{real}", se esperaba "{valor}"'


@paso('el campo "{campo}" muestra el valor ""')
def muestra_vacio(pantalla, campo):
    real = pantalla.valor(campo)
    assert not (real or "").strip(), f'"{campo}" muestra "{real}", se esperaba vacío'


@paso('el campo "{campo}" muestra el sufijo "{sufijo}"')
def muestra_sufijo(pantalla, campo, sufijo):
    real = pantalla.valor(campo)
    assert normalizar(real).endswith(normalizar(sufijo)), f'"{campo}" = "{real}" no termina en "{sufijo}"'


def _bloqueado(pantalla, campo) -> bool:
    ctl = pantalla.campo(campo)
    return ctl.is_disabled() or not ctl.is_editable()


@paso('el campo "{campo}" se muestra bloqueado')
def campo_bloqueado(pantalla, campo):
    assert _bloqueado(pantalla, campo), f'El campo "{campo}" se puede editar'


@paso('los campos "{campos}" se muestran bloqueados')
def campos_bloqueados(pantalla, campos):
    no = [c for c in lista(campos) if not _bloqueado(pantalla, c)]
    assert not no, f"Se pueden editar: {', '.join(no)}"


@paso('los campos "{campos}" se muestran editables')
def campos_editables(pantalla, campos):
    no = [c for c in lista(campos) if _bloqueado(pantalla, c)]
    assert not no, f"Están bloqueados: {', '.join(no)}"


def _pendiente(pantalla, campo) -> bool:
    ctl = pantalla.campo(campo)
    clase = (ctl.get_attribute("class") or "").lower()
    return ((ctl.get_attribute("aria-invalid") or "").lower() == "true"
            or any(k in clase for k in ("error", "invalid", "pendiente", "required"))
            or ctl.evaluate("e => e.matches(':invalid')"))


@paso('el campo "{campo}" se marca como pendiente de completar')
def campo_pendiente(pantalla, campo):
    assert _pendiente(pantalla, campo), f'El campo "{campo}" no se marca como pendiente'


@paso('los campos "{campos}" se marcan como pendientes de completar')
def campos_pendientes(pantalla, campos):
    no = [c for c in lista(campos) if not _pendiente(pantalla, c)]
    assert not no, f"No se marcan como pendientes: {', '.join(no)}"


# ---------------------------------------------------------------- mensajes y ventanas
@paso('valido que se muestra el mensaje "{mensaje}"')
def mensaje(pantalla, dialogos, mensaje):
    if any(normalizar(mensaje) in normalizar(d) for d in dialogos):
        return
    expect(pantalla.mensaje_visible(mensaje)).to_be_visible()


@paso('se muestra el formulario "{titulo}"')
def formulario(pantalla, titulo):
    expect(pantalla.page.get_by_text(titulo).locator("visible=true").first).to_be_visible()


EXITO = re.compile(r"(guardad|registrad|grabad|actualizad)\w*( correctamente| con [eé]xito)?|correctamente|[eé]xito", re.I)


@paso("el registro se guarda correctamente")
def guardado_ok(pantalla, dialogos):
    if any(EXITO.search(d) for d in dialogos):
        return
    expect(pantalla.page.get_by_text(EXITO).locator("visible=true").first).to_be_visible()


@paso("el registro no se guarda")
def no_guardado(pantalla, dialogos):
    pantalla.page.wait_for_timeout(1_000)
    assert not any(EXITO.search(d) and "no" not in normalizar(d)[:10] for d in dialogos), "Se mostró mensaje de guardado"
    assert pantalla.page.get_by_text(EXITO).locator("visible=true").count() == 0, "Se mostró mensaje de guardado"


VENTANA = "[role=dialog]:visible, .modal:visible, .ui-dialog:visible, .swal2-popup:visible"


@paso("se muestra la ventana de confirmación")
def ventana_confirmacion(pantalla, dialogos):
    if dialogos:
        return
    expect(pantalla.page.locator(VENTANA).first).to_be_visible()


@paso("no se muestra la ventana de confirmación")
def sin_ventana_confirmacion(pantalla, dialogos):
    pantalla.page.wait_for_timeout(800)
    assert not dialogos and pantalla.page.locator(VENTANA).count() == 0, "Se mostró una ventana de confirmación"


@paso("se muestra una ventana emergente de aviso")
def ventana_aviso(pantalla, dialogos):
    ventana_confirmacion(pantalla, dialogos)


@paso('el botón "{boton}" del panel está deshabilitado')
def boton_deshabilitado(pantalla, boton):
    expect(pantalla.boton(boton)).to_be_disabled()


@paso('el botón "{boton}" del panel está habilitado')
def boton_habilitado(pantalla, boton):
    expect(pantalla.boton(boton)).to_be_enabled()


# ---------------------------------------------------------------- grilla y base de datos
@paso('valido en base de datos con la consulta "{consulta}"')
def valido_bd(settings, evidencia, consulta):
    q = datos.Consulta(settings.proyecto_dir, consulta)
    filas, total = q.ejecutar(settings.es_mock)
    evidencia.texto(f"BD {consulta}", f"SQL:\n" + ";\n".join(q.sentencias) +
                    f"\n\nResultado: {total} (esperado {q.esperado})\nFilas: {filas[:20]}")
    assert q.cumple(total), f'La consulta "{consulta}" devolvió {total}; se esperaba {q.esperado}'


@paso('la grilla muestra la misma cantidad de registros que la consulta "{consulta}"')
def grilla_vs_bd(pantalla, settings, evidencia, consulta):
    q = datos.Consulta(settings.proyecto_dir, consulta)
    en_grilla = pantalla.conteo_grilla()
    _, en_bd = q.ejecutar(settings.es_mock)
    evidencia.texto(f"Grilla vs {consulta}", f"Grilla: {en_grilla}\nBD: {en_bd}")
    # La grilla pagina: solo se comparan las primeras 1000 filas (o el límite de la grilla).
    esperado = min(en_bd, 1000)
    assert en_grilla == esperado, f"La grilla muestra {en_grilla}, se esperaban {esperado} (de {en_bd} en BD)"


def _columna(pantalla, columna) -> list[str]:
    cab = [normalizar(t) for t in pantalla.page.locator("table thead th").locator("visible=true").all_inner_texts()]
    if normalizar(columna) not in cab:
        raise AssertionError(f'La grilla no tiene la columna "{columna}"')
    i = cab.index(normalizar(columna)) + 1
    return pantalla.page.locator(f"table tbody tr td:nth-child({i})").locator("visible=true").all_inner_texts()


@paso('la grilla muestra únicamente registros con "{columna}" igual a "{valor}"')
def grilla_igual(pantalla, columna, valor):
    vals = _columna(pantalla, columna)
    assert vals, "La grilla no muestra registros"
    otros = sorted({v for v in vals if normalizar(v) != normalizar(valor)})
    assert not otros, f'"{columna}" muestra también: {otros[:10]}'


@paso('la grilla muestra únicamente registros con "{columna}" distinto de "{valor}"')
def grilla_distinto(pantalla, columna, valor):
    vals = _columna(pantalla, columna)
    assert all(normalizar(v) != normalizar(valor) for v in vals), f'Hay registros con "{columna}" = "{valor}"'


# ---------------------------------------------------------------- registros existentes y grilla
@paso('que existe un {entidad} con datos "{nombre}"')
def existe_registro(settings, memoria, evidencia, entidad, nombre):
    """Precondición: el dato existe (no se crea nada). Si el .yaml trae 'consulta', se verifica en BD."""
    d = datos.cargar_dato_completo(settings.proyecto_dir, nombre)
    if d.get("consulta"):
        valido_bd(settings, evidencia, d["consulta"])
    memoria.setdefault("datos", {})[nombre] = d


@paso('que existe un {entidad} del dato "{nombre}"')
def existe_registro_dato(settings, memoria, evidencia, entidad, nombre):
    existe_registro(settings, memoria, evidencia, entidad, nombre)


def _dato(settings, memoria, nombre) -> dict:
    return memoria.get("datos", {}).get(nombre) or datos.cargar_dato_completo(settings.proyecto_dir, nombre)


@paso('doy doble clic en el registro del dato "{nombre}"')
def doble_clic_dato(pantalla, settings, memoria, nombre):
    pantalla.fila_con(_dato(settings, memoria, nombre)["identificador"]).dblclick()


@paso('filtro por "{campo}" con el valor del dato "{nombre}"')
def filtro_dato(pantalla, settings, memoria, campo, nombre):
    d = _dato(settings, memoria, nombre)
    filtro(pantalla, campo, str(d["campos"].get(campo, d["identificador"])))


@paso("abro la edición del registro")
def abro_edicion(pantalla):
    pantalla.boton("Editar|Modificar|Actualizar").click()


@paso('presiono "{boton}"')
def presiono(pantalla, boton):
    el = pantalla.boton(boton)
    if el.count() == 0:
        el = pantalla.texto_clicable(boton)
    el.click()


@paso('selecciono "{opcion}"')
def selecciono_texto(pantalla, opcion):
    pantalla.texto_clicable(opcion).click()


@paso("se muestra la sección de filtros")
def seccion_filtros(pantalla):
    expect(pantalla.page.get_by_text(re.compile(r"^\s*filtros?\b", re.I)).locator("visible=true").first).to_be_visible()


@paso('se muestran los botones "{botones}" en el panel')
def botones_visibles(pantalla, botones):
    faltan = [b for b in lista(botones) if pantalla.boton(b).count() == 0]
    assert not faltan, f"No se muestran los botones: {', '.join(faltan)}"


@paso('no se muestra la ventana "{titulo}"')
def sin_ventana(pantalla, titulo):
    pantalla.page.wait_for_timeout(800)
    assert pantalla.page.get_by_text(titulo).locator("visible=true").count() == 0, f'Se muestra la ventana "{titulo}"'


@paso('los campos "{campos}" muestran los valores del dato "{nombre}"')
def campos_valores_dato(pantalla, settings, memoria, campos, nombre):
    d = _dato(settings, memoria, nombre)["campos"]
    nombres = lista(campos)
    for c in nombres:
        if c not in d:
            raise AssertionError(f'El dato "{nombre}" no define el campo "{c}"')
    malos = []
    limite = time.time() + 10
    while True:
        malos = []
        for c in nombres:
            real = pantalla.valor(c)
            if normalizar(real) != normalizar(str(d[c])):
                malos.append(f'{c}: "{real}" (esperado "{d[c]}")')
        if not malos or time.time() >= limite:
            break
        # El autocompletado de algunos campos llega por AJAX después del
        # doble clic en la lupa; esperar sin ocultar un valor incorrecto.
        time.sleep(0.2)
    assert not malos, "; ".join(malos)


@paso('la columna "{columna}" de los registros muestra "{valor}"')
def columna_todos(pantalla, columna, valor):
    grilla_igual(pantalla, columna, valor)


@paso('la columna "{columna}" del nuevo registro muestra "{valor}"')
def columna_ultimo(pantalla, columna, valor):
    vals = pantalla.textos_columna(columna)
    assert vals, "La grilla no muestra registros"
    assert normalizar(vals[-1]) == normalizar(valor), f'"{columna}" del nuevo registro muestra "{vals[-1]}", se esperaba "{valor}"'


# ---------------------------------------------------------------- lupa / ventana emergente
@paso('abro la búsqueda del campo "{campo}"')
def abro_busqueda(pantalla, campo):
    pantalla.lupa(campo).click()
    pantalla.ventana()


def _elegir_en_ventana(pantalla, campo, valor):
    abro_busqueda(pantalla, campo)
    fila = pantalla.fila_con(valor, pantalla.ventana())
    fila.dblclick()


@paso('selecciono en la búsqueda del campo "{campo}" el valor "{valor}"')
def elijo_en_busqueda(pantalla, campo, valor):
    _elegir_en_ventana(pantalla, campo, valor)


@paso('selecciono en la búsqueda del campo "{campo}" el valor del dato "{nombre}"')
def elijo_en_busqueda_dato(pantalla, settings, memoria, campo, nombre):
    _elegir_en_ventana(pantalla, campo, _dato(settings, memoria, nombre)["identificador"])


@paso('la ventana emergente muestra únicamente las opciones "{opciones}"')
def ventana_solo_opciones(pantalla, opciones):
    reales = pantalla.textos_columna(None, pantalla.ventana())
    esperadas = lista(opciones)
    assert sorted(map(normalizar, reales)) == sorted(map(normalizar, esperadas)), (
        f"La ventana muestra {reales or 'ninguna opción'}; se esperaba únicamente {esperadas}")


@paso('la ventana emergente no contiene las opciones "{opciones}"')
def ventana_sin_opciones(pantalla, opciones):
    reales = {normalizar(t) for t in pantalla.textos_columna(None, pantalla.ventana())}
    sobran = [o for o in lista(opciones) if normalizar(o) in reales]
    assert not sobran, f"La ventana contiene y no debería: {', '.join(sobran)}"


@paso('la ventana emergente muestra las columnas "{columnas}"')
def ventana_columnas(pantalla, columnas):
    cab = {normalizar(c) for c in pantalla.cabeceras(pantalla.ventana())}
    faltan = [c for c in lista(columnas) if normalizar(c) not in cab]
    assert not faltan, f"La ventana no muestra las columnas: {', '.join(faltan)}"


@paso('la ventana emergente muestra los mismos registros que la consulta "{consulta}"')
def ventana_vs_bd(pantalla, settings, evidencia, consulta):
    n = pantalla.filas_grilla(pantalla.ventana()).count()
    q = datos.Consulta(settings.proyecto_dir, consulta)
    _, total = q.ejecutar(settings.es_mock)
    evidencia.texto(f"Ventana vs {consulta}", f"Ventana: {n}\nBD: {total}")
    assert n == total, f"La ventana muestra {n} registros y la consulta {consulta} devuelve {total}"


@paso('la ventana emergente no muestra registros con "{estados}"')
def ventana_sin_estados(pantalla, estados):
    v = pantalla.ventana()
    for e in lista(estados):
        n = pantalla.filas_grilla(v).filter(has_text=re.compile(rf"\b{re.escape(e)}\b", re.I)).count()
        assert n == 0, f'La ventana muestra {n} registros en estado "{e}"'
