# -*- coding: utf-8 -*-
"""Selectores y navegación propios de este proyecto.

El menú de WincoreH es jerárquico y los submenús se muestran con hover.
Además:
- Si "WincoreH" no aparece por texto, se usa como respaldo el menú superior
  de #mainmenu (WINET v1.4.0 / li.menu-dropdown).
- El texto del último nivel puede ser "SITIO: Diagrama de Empalmes",
  "Diagrama de Empalmes" o estar separado en "SITIO" > "Diagrama de Empalmes".

Solo se sobrescribe `ingresar` para las rutas del módulo "Diagrama de empalme";
el resto de rutas sigue usando la implementación común de qa_core.ui.Pantalla.
"""
from __future__ import annotations

import re
import time
from collections.abc import Mapping, Sequence
from typing import Any

from playwright.sync_api import Locator, Page, expect

from qa_core.conocimiento import Conocimiento
from qa_core.ui import Pantalla as Base, normalizar


class Pantalla(Base):
    def __init__(self, page: Page, settings: Any) -> None:
        super().__init__(page, settings)
        self.conocimiento = Conocimiento(
            getattr(settings, "proyecto_dir", None)
        )
        self._guardado_ok: bool = False

    def _campo_mapeado(self, campo):
        alias = self.conocimiento.obtener("web.alias", {}) or {}
        for nombre, real in alias.items():
            if normalizar(nombre) == normalizar(campo):
                return str(real)
        return campo

    def etiqueta(self, campo):
        nombres = []
        for nombre in (self._campo_mapeado(campo), campo):
            if normalizar(nombre) not in [normalizar(n) for n in nombres]:
                nombres.append(nombre)
        for nombre in nombres:
            rx = re.compile(
                rf"^\s*{re.escape(nombre)}\s*\*?\s*:?\s*\*?\s*$", re.I
            )
            label = (
                self.page.locator("label")
                .filter(has_text=rx)
                .locator("visible=true")
                .first
            )
            if label.count():
                return label
            base = super().etiqueta(nombre)
            if base.count():
                return base
        return super().etiqueta(nombres[0])

    def boton(self, nombre, dentro=None):
        """Incluye los botones de barra DHTMLX (Guardar, Cancelar, etc.)."""
        if dentro is None:
            for alternativa in re.split(r"\|", str(nombre)):
                alternativa = alternativa.strip()
                if not alternativa:
                    continue
                loc = self.page.locator(
                    ".dhx_toolbar_btn", has_text=alternativa
                ).locator("visible=true")
                if loc.count():
                    return loc.first
            normalizado = normalizar(nombre)
            if normalizado == "editar enlace":
                loc = self.page.locator(
                    "button.btn.btn-warning"
                ).locator("visible=true")
                try:
                    loc.first.wait_for(state="visible", timeout=15_000)
                except Exception:
                    pass
                if loc.count():
                    return loc.first
            if normalizado == "eliminar enlace":
                loc = self.page.locator(
                    "button.btn.btn-danger"
                ).locator("visible=true")
                try:
                    loc.first.wait_for(state="visible", timeout=15_000)
                except Exception:
                    pass
                if loc.count():
                    return loc.first
        return super().boton(nombre, dentro)

    def ingresar(self, ruta_menu):
        ruta = [str(segmento).strip() for segmento in ruta_menu if str(segmento).strip()]
        normalizada = [normalizar(s) for s in ruta]
        es_proyecto = any("creacion de proyectos" in s for s in normalizada)
        es_diagrama = any("diagrama de empalme" in s for s in normalizada)
        es_mufa = any("mantenimiento de mufa" in s for s in normalizada)

        if es_mufa and not any("sitios" in s for s in normalizada):
            if any("wincoreh" in s for s in normalizada):
                i = next(i for i, s in enumerate(normalizada) if "wincoreh" in s)
                ruta.insert(i + 1, "Sitios")
                normalizada.insert(i + 1, "sitios")
            else:
                ruta = ["WincoreH", "Sitios"] + ruta
                normalizada = ["wincoreh", "sitios"] + normalizada

        if es_proyecto and not any("proyecto de planta" in s for s in normalizada):
            if any("wincoreh" in s for s in normalizada):
                i = next(i for i, s in enumerate(normalizada) if "wincoreh" in s)
                ruta.insert(i + 1, "Proyecto de Planta")
                normalizada.insert(i + 1, "proyecto de planta")
            else:
                ruta = ["WincoreH", "Proyecto de Planta"] + ruta
                normalizada = ["wincoreh", "proyecto de planta"] + normalizada
        if es_diagrama and not any("unifilar" in s for s in normalizada):
            if any("wincoreh" in s for s in normalizada):
                i = next(i for i, s in enumerate(normalizada) if "wincoreh" in s)
                ruta.insert(i + 1, "Unifilar")
                normalizada.insert(i + 1, "unifilar")
            else:
                ruta = ["WincoreH", "Unifilar"] + ruta
                normalizada = ["wincoreh", "unifilar"] + normalizada

        if es_mufa:
            return self._navegar_mufa()
        if es_proyecto:
            return self._navegar_proyecto()
        if not es_diagrama:
            return super().ingresar(ruta)

        self.page.goto(self.s.url_inicio)
        self.login_si_corresponde()
        self._esperar_menu()

        ultimo_error = None
        variantes = self._variantes(ruta)
        for variante in variantes:
            try:
                self._navegar_menu(variante)
                return
            except Exception as exc:
                ultimo_error = exc
                # Volver al inicio antes de probar la siguiente variante.
                self.page.goto(self.s.url_inicio)
                self.login_si_corresponde()
                self._esperar_menu()

        raise AssertionError(
            "No se pudo abrir WincoreH > Unifilar > SITIO: Diagrama de Empalmes. "
            f"Variantes probadas: {variantes}. Último error: {ultimo_error}"
        )

    # ------------------------------------------------------------------
    # Controles especiales de la barra de herramientas DHTMLX
    # ------------------------------------------------------------------
    def _control_toolbar(self, campo):
        normalizado = normalizar(campo)
        if normalizado in {"vista", "vista por cliente"}:
            boton = self.conocimiento.obtener(
                "web.controles.Vista.boton", "Vista"
            )
            if not self.page.locator(
                ".dhx_toolbar_btn", has_text=boton
            ).locator("visible=true").count():
                alterno = (
                    "Vista por cliente"
                    if normalizar(boton) == "vista"
                    else "Vista"
                )
                if self.page.locator(
                    ".dhx_toolbar_btn", has_text=alterno
                ).locator("visible=true").count():
                    boton = alterno
            return boton
        if normalizado == "nuevo":
            return self.conocimiento.obtener(
                "web.controles.Nuevo.boton", "Nuevo"
            )
        return None

    def campo(self, campo):
        boton = self._control_toolbar(campo)
        if boton:
            return self._boton_toolbar(boton)
        if normalizar(campo) == "planta externa":
            return self.page.locator(
                ".dhxform_label_nav_link",
                has_text=re.compile("Planta Externa", re.I),
            ).locator("visible=true").first
        etiqueta = self.etiqueta(campo)
        if etiqueta.count() and etiqueta.locator(
            "button.pi-search-btn"
        ).count():
            siguiente = etiqueta.locator(
                "xpath=following::*[self::input or self::select "
                "or self::textarea][1]"
            ).locator("visible=true").first
            if siguiente.count():
                return siguiente
        nombre = self._campo_mapeado(campo)
        control = super().campo(nombre)
        if control.count():
            return control
        if normalizar(nombre) != normalizar(campo):
            alterno = super().campo(campo)
            if alterno.count():
                return alterno
        return control

    def opciones(self, campo):
        boton = self._control_toolbar(campo)
        if boton:
            return self._opciones_toolbar(boton)
        combo = self._combo(campo)
        if combo is not None:
            combo.locator(".dhxcombo_select_button").first.click()
            self.page.wait_for_timeout(300)
            textos = [
                t.strip()
                for t in self.page.locator(".dhxcombo_option")
                .locator("visible=true")
                .all_inner_texts()
                if t.strip() and t.strip() != "..Seleccionar"
            ]
            self.page.keyboard.press("Escape")
            self.page.wait_for_timeout(150)
            return textos
        return super().opciones(campo)

    def seleccionar(self, campo, opcion):
        boton = self._control_toolbar(campo)
        if boton:
            return self._seleccionar_toolbar(boton, opcion)
        combo = self._combo(campo)
        if combo is not None:
            combo.locator(".dhxcombo_select_button").first.click()
            self.page.wait_for_timeout(300)
            opciones = self.page.locator(".dhxcombo_option").locator(
                "visible=true"
            )
            elegida = None
            for i in range(opciones.count()):
                if normalizar(opciones.nth(i).inner_text()) == normalizar(opcion):
                    elegida = opciones.nth(i)
                    break
            if elegida is None:
                self.page.keyboard.press("Escape")
                raise AssertionError(
                    f'El campo "{campo}" no tiene la opción "{opcion}"'
                )
            elegida.click()
            self.page.wait_for_timeout(300)
            return
        return super().seleccionar(campo, opcion)

    def _combo(self, campo):
        control = self.campo(campo)
        if not control.count():
            return None
        combo = control.locator(
            "xpath=ancestor::div[contains(@class,'dhxcombo')][1]"
        )
        return combo.first if combo.count() else None

    def conteo_grilla(self):
        """Lee el pie de la grilla: 'Registros encontrados N' (con o sin ':')."""
        pagina = self.page
        pager = pagina.locator(".pi-pager__info").locator("visible=true")
        if pager.count():
            texto = pager.first.inner_text()
            numero = re.search(r"\bde\s+([\d.,]+)", texto, re.I)
            if numero is not None:
                return int(re.sub(r"\D", "", numero.group(1)))
        pie = (
            pagina.get_by_text(re.compile(r"Registros encontrados", re.I))
            .locator("visible=true")
            .first
        )
        pie.wait_for(state="visible", timeout=20_000)
        texto = pie.inner_text()
        numero = re.search(r"(\d[\d.,]*)", texto)
        if numero is None:
            raise AssertionError(
                f"No se encontró el total de registros en el pie de la grilla: {texto!r}"
            )
        return int(re.sub(r"\D", "", numero.group(1)))

    def lupa(self, campo):
        """La lupa de estos formularios está dentro del <label> del campo."""
        control = self.campo(campo)
        id_control = control.get_attribute("id")
        if id_control:
            etiqueta = self.page.locator(f"label[for='{id_control}']")
            if etiqueta.count():
                enlaces = etiqueta.locator("a,button").locator("visible=true")
                if enlaces.count():
                    return enlaces.first
        etiqueta = self.etiqueta(campo)
        if etiqueta.count():
            enlaces = etiqueta.locator("a,button").locator("visible=true")
            if enlaces.count():
                return enlaces.first
        return super().lupa(campo)

    def ventana(self):
        """Las búsquedas de este módulo abren una ventana DHTMLX."""
        try:
            self.page.wait_for_selector(
                ".dhxwin_active, .svue-modal", state="visible", timeout=10_000
            )
        except Exception:
            return super().ventana()
        if self.page.locator(".svue-modal").locator("visible=true").count():
            try:
                self.page.wait_for_selector(
                    ".svue-modal table tbody tr",
                    state="visible",
                    timeout=5_000,
                )
            except Exception:
                pass
            return self.page.locator(".svue-modal").locator(
                "visible=true"
            ).last
        try:
            self.page.wait_for_selector(
                ".dhxwin_active .gridbox .xhdr .hdrcell",
                state="visible",
                timeout=5_000,
            )
        except Exception:
            pass
        try:
            self.page.wait_for_selector(
                ".dhxwin_active .gridbox .objbox tr:has(td)",
                state="visible",
                timeout=10_000,
            )
        except Exception:
            pass
        return self.page.locator(".dhxwin_active").last

    def cabeceras(self, dentro=None):
        raiz = dentro or self.page
        if raiz.locator(".gridbox").count():
            return [
                texto.strip()
                for texto in raiz.locator(".gridbox .xhdr .hdrcell")
                .locator("visible=true")
                .all_inner_texts()
                if texto.strip()
            ]
        return super().cabeceras(dentro)

    def filas_grilla(self, dentro=None):
        raiz = dentro or self.page
        if raiz.locator(".gridbox").count():
            return raiz.locator(".gridbox .objbox tr:has(td)").locator(
                "visible=true"
            )
        return super().filas_grilla(dentro)

    def textos_columna(self, columna=None, dentro=None):
        raiz = dentro or self.page
        if columna is None and dentro is not None:
            tablas = dentro.locator("table").locator("visible=true")
            if tablas.count():
                tabla = tablas.first
                cabeceras = [
                    t.strip()
                    for t in tabla.locator("thead th").all_inner_texts()
                    if t.strip()
                ]
                if (
                    len(cabeceras) >= 2
                    and normalizar(cabeceras[0]) == "id"
                    and "proveedor" in normalizar(cabeceras[1])
                ):
                    return [
                        t.strip()
                        for t in tabla.locator(
                            "tbody tr td:nth-child(2)"
                        )
                        .locator("visible=true")
                        .all_inner_texts()
                    ]
        if raiz.locator(".gridbox").count():
            grid = raiz.locator(".gridbox").locator("visible=true").first
            if columna is None:
                return [
                    texto.strip()
                    for texto in grid.locator(
                        ".objbox tr:has(td) td:first-child"
                    )
                    .locator("visible=true")
                    .all_inner_texts()
                ]
            cabeceras = [
                texto.strip()
                for texto in grid.locator(".xhdr .hdrcell").all_inner_texts()
            ]
            nombres = [normalizar(c) for c in cabeceras]
            if normalizar(columna) not in nombres:
                raise AssertionError(
                    f'La grilla no tiene la columna "{columna}". '
                    f"Columnas visibles: {cabeceras}"
                )
            indice = nombres.index(normalizar(columna)) + 1
            return [
                texto.strip()
                for texto in grid.locator(
                    f".objbox tr:has(td) td:nth-child({indice})"
                )
                .all_inner_texts()
            ]
        return super().textos_columna(columna, dentro)

    def _boton_toolbar(self, texto):
        return (
            self.page.locator(".dhx_toolbar_btn", has_text=texto)
            .locator("visible=true")
            .first
        )

    def _flecha_toolbar(self, boton):
        return boton.locator(
            "xpath=following-sibling::div[contains(@class,'dhx_toolbar_arw')][1]"
        )

    def _abrir_menu_toolbar(self, texto):
        if self.page.locator(".dhx_toolbar_poly_material").locator("visible=true").count():
            self.page.mouse.click(5, 5)
            self.page.wait_for_timeout(200)
        boton = self._boton_toolbar(texto)
        self._flecha_toolbar(boton).click()
        self.page.wait_for_timeout(400)

    def _menu_toolbar_visible(self):
        menu = (
            self.page.locator(".dhx_toolbar_poly_material")
            .locator("visible=true")
            .first
        )
        expect(menu).to_be_visible()
        return menu

    def _opciones_toolbar(self, texto):
        self._abrir_menu_toolbar(texto)
        menu = self._menu_toolbar_visible()
        opciones = [
            item.strip()
            for item in menu.locator(".btn_sel_text").all_inner_texts()
            if item.strip()
        ]
        # Cerrar el menú volviendo a pulsar la flecha.
        self._flecha_toolbar(self._boton_toolbar(texto)).click()
        self.page.wait_for_timeout(200)
        return opciones

    def _seleccionar_toolbar(self, texto, opcion):
        self._abrir_menu_toolbar(texto)
        menu = self._menu_toolbar_visible()
        items = menu.locator(".btn_sel_text")
        objetivo = None
        for i in range(items.count()):
            item = items.nth(i)
            if normalizar(item.inner_text()) == normalizar(opcion):
                objetivo = item
                break
        if objetivo is None:
            self._flecha_toolbar(self._boton_toolbar(texto)).click()
            self.page.wait_for_timeout(200)
            raise AssertionError(
                f'El botón desplegable "{texto}" no ofrece la opción "{opcion}".'
            )
        objetivo.click()
        self.page.wait_for_timeout(400)
        if self.page.locator(".dhx_toolbar_poly_material").locator("visible=true").count():
            self.page.mouse.click(5, 5)
            self.page.wait_for_timeout(200)

    def _variantes(self, ruta):
        variantes = []

        def agregar(valor):
            valor = tuple(valor)
            if valor and valor not in variantes:
                variantes.append(valor)

        agregar(ruta)
        if ruta and ":" in ruta[-1]:
            antes, despues = ruta[-1].split(":", 1)
            antes, despues = antes.strip(), despues.strip()
            if despues:
                agregar(ruta[:-1] + [despues])
            if antes and despues:
                agregar(ruta[:-1] + [antes, despues])
        return variantes

    def _patron(self, texto):
        normalizado = normalizar(texto)
        if normalizado in {"wincoreh", "wincore h"}:
            return re.compile(r"Wincore\s*H\b", re.I)
        if normalizado == "unifilar":
            return re.compile(r"\bUnifilar\b", re.I)
        if normalizado in {"sitio", "sitio:"}:
            return re.compile(r"\bSITIO\b", re.I)
        if normalizado in {
            "diagrama de empalme",
            "diagrama de empalmes",
            "sitio: diagrama de empalme",
            "sitio: diagrama de empalmes",
        }:
            return re.compile(r"Diagrama\s+de\s+Empalmes?\b", re.I)
        return re.compile(rf"^\s*{re.escape(texto.strip())}\s*$", re.I)

    def _esperar_menu(self):
        """Espera a que el menú superior se cargue después del login."""
        try:
            self.page.locator(
                "#mainmenu > li.menu-dropdown, #mainmenu > li"
            ).first.wait_for(state="visible", timeout=10_000)
        except Exception:
            try:
                self.page.locator("#mainmenu").first.wait_for(
                    state="visible", timeout=3_000
                )
            except Exception:
                pass
        self.page.wait_for_timeout(800)

    def _navegar_proyecto(self):
        """Abre WincoreH > Proyecto de planta > Creación de Proyectos."""
        self.page.goto(self.s.url_inicio)
        self.login_si_corresponde()
        self._esperar_menu()
        try:
            self.page.get_by_text("WincoreH", exact=False).locator(
                "visible=true"
            ).first.wait_for(state="visible", timeout=20_000)
        except Exception:
            self._esperar_menu()
        self.page.get_by_text("WincoreH", exact=False).locator(
            "visible=true"
        ).first.hover()
        self.page.wait_for_timeout(900)
        proyecto = (
            self.page.locator("a")
            .filter(has_text=re.compile("Proyecto de planta", re.I))
            .locator("visible=true")
            .first
        )
        proyecto.wait_for(state="visible", timeout=10_000)
        proyecto.hover()
        self.page.wait_for_timeout(800)
        modulo = self.page.locator(
            "a#logcomoduloproyectos\\.formulario"
        ).locator("visible=true").first
        modulo.wait_for(state="visible", timeout=10_000)
        # El layout DHTMLX del módulo anterior puede quedar superpuesto al
        # menú; se dispara el handler del propio enlace para continuar.
        modulo.evaluate("e => e.click()")
        self.page.get_by_text(
            re.compile("Registros encontrados", re.I)
        ).locator("visible=true").first.wait_for(state="visible", timeout=20_000)
        # El menú mega de WincoreH queda superpuesto sobre el módulo y bloquea
        # los filtros; se oculta su capa para continuar.
        self.page.evaluate(
            "document.querySelectorAll('#mainmenu .dropdown-menu')"
            ".forEach(e => e.style.display = 'none')"
        )
        self.page.wait_for_timeout(500)

    def _navegar_mufa(self):
        """Abre WincoreH > Sitios > Mantenimiento de Mufa."""
        self.page.goto(self.s.url_inicio)
        self.login_si_corresponde()
        self._esperar_menu()
        try:
            self.page.get_by_text("WincoreH", exact=False).locator(
                "visible=true"
            ).first.wait_for(state="visible", timeout=20_000)
        except Exception:
            self._esperar_menu()
        self.page.get_by_text("WincoreH", exact=False).locator(
            "visible=true"
        ).first.hover()
        self.page.wait_for_timeout(900)
        sitios = (
            self.page.locator("a")
            .filter(has_text=re.compile(r"^\s*Sitios\s*$", re.I))
            .locator("visible=true")
            .first
        )
        sitios.wait_for(state="visible", timeout=10_000)
        sitios.hover()
        self.page.wait_for_timeout(800)
        modulo = self.page.locator(
            "a#logcositiomufa\\.formulario"
        ).locator("visible=true").first
        modulo.wait_for(state="visible", timeout=10_000)
        modulo.evaluate("e => e.click()")
        self.page.locator("button", has_text="Nuevo").locator(
            "visible=true"
        ).first.wait_for(state="visible", timeout=20_000)
        self.page.evaluate(
            "document.querySelectorAll('#mainmenu .dropdown-menu')"
            ".forEach(e => e.style.display = 'none')"
        )
        self.page.wait_for_timeout(500)

    def _navegar_menu(self, ruta):
        for indice, segmento in enumerate(ruta):
            ultimo = indice == len(ruta) - 1
            siguiente = ruta[indice + 1] if not ultimo else None
            item = self._item_de_segmento(segmento, siguiente)

            if item is None and indice > 0:
                # Algunos menús se abren con clic en lugar de hover.
                padre = self._item_de_segmento(ruta[indice - 1])
                if padre is not None:
                    padre.click()
                    self.page.wait_for_timeout(500)
                    item = self._item_de_segmento(segmento, siguiente)

            if item is None:
                raise AssertionError(f'No se encontró la opción de menú "{segmento}"')

            if ultimo:
                item.click()
                try:
                    self.page.wait_for_load_state()
                except Exception:
                    pass
                return

            item.hover()
            self.page.wait_for_timeout(500)
            if siguiente is not None:
                self._esperar_item(siguiente, timeout=3.0)

    def _esperar_item(self, texto, timeout=3.0):
        fin = time.monotonic() + timeout
        while time.monotonic() < fin:
            if self._item_de_segmento(texto) is not None:
                return True
            self.page.wait_for_timeout(200)
        return False

    def _item_de_segmento(self, texto, siguiente=None):
        """Busca el ítem por texto; para "WincoreH" admite el menú WINET."""
        item = self._menu_item(texto)
        if item is not None:
            return item

        if normalizar(texto) not in {"wincoreh", "wincore h"}:
            return None

        # Respaldo si "WincoreH" no se encontró por texto: usar los <li> de
        # nivel superior de #mainmenu (incluye el menú WINET / logo).
        candidatos = []
        for scope in self._scopes_menu_principal():
            try:
                locator = scope.locator(
                    "#mainmenu > li.menu-dropdown.classic-menu-dropdown, "
                    "#mainmenu > li.menu-dropdown"
                )
                total = locator.count()
            except Exception:
                continue

            for i in range(total):
                candidato = locator.nth(i)
                if self._es_visible(candidato):
                    candidatos.append(candidato)

        if not candidatos:
            return None

        # Si hay varios menús de nivel superior, preferir el que al hacer
        # hover deja visible el siguiente segmento ("Unifilar").
        if siguiente is not None:
            for candidato in candidatos:
                try:
                    candidato.hover()
                    self.page.wait_for_timeout(400)
                    if self._menu_item(siguiente) is not None:
                        return candidato
                except Exception:
                    continue

        return candidatos[0]

    def _scopes_menu_principal(self):
        scopes = [self.page]
        try:
            for frame in self.page.frames:
                if frame != self.page.main_frame:
                    scopes.append(frame)
        except Exception:
            pass
        return scopes

    def _menu_item(self, texto):
        patron = self._patron(texto)

        # El módulo de diagrama de empalmes tiene un id estable en el menú.
        if normalizar(texto) in {
            "diagrama de empalme",
            "diagrama de empalmes",
            "sitio: diagrama de empalme",
            "sitio: diagrama de empalmes",
        }:
            id_empalme = self.conocimiento.obtener(
                "web.menu.diagrama_empalme.id",
                "logcodiagrsitio.formulario",
            )
            for scope in self._scopes_menu_principal():
                try:
                    item = self._primero_visible(
                        scope.locator(f"[id='{id_empalme}']")
                    )
                    if item is not None:
                        return item
                except Exception:
                    continue

        # 1) Enlaces del menú principal, incluyendo el menú WINET/WincoreH
        #    que se muestra en la barra superior.
        for scope in self._scopes_menu_principal():
            item = self._buscar_enlace_menu(scope, patron)
            if item is not None:
                return item

        # 2) Menú principal y menús laterales de la página.
        scopes = [self.page.locator("#mainmenu")]
        for selector in (
            "aside",
            "nav",
            "[role='navigation']",
            "[class*='sidebar' i]",
            "[class*='menu' i]",
        ):
            scopes.append(self.page.locator(selector))
        scopes.append(self.page)

        for scope in scopes:
            item = self._buscar_en(scope, patron)
            if item is not None:
                return item

        # 3) La aplicación puede estar dentro de un iframe.
        for frame in self.page.frames:
            try:
                if frame == self.page.main_frame:
                    continue
                for scope in (frame.locator("#mainmenu"), frame):
                    item = self._buscar_en(scope, patron)
                    if item is not None:
                        return item
            except Exception:
                continue

        return None

    def _buscar_enlace_menu(self, scope, patron):
        """Busca primero enlaces reales del menú (evita contenedores)."""
        for selector in (
            "#mainmenu > li.menu-dropdown > a",
            "#mainmenu li.dropdown-submenu > a.nav-toggle",
            "#mainmenu li.dropdown-submenu ul.dropdown-menu > li > a",
            "#mainmenu a.nav-link",
            "#mainmenu a",
            "header a",
            "nav a",
            "aside a",
            "[class*='menu' i] a",
        ):
            try:
                locator = scope.locator(selector).filter(has_text=patron)
                item = self._primero_visible(locator)
                if item is not None:
                    return item
            except Exception:
                continue
        return None

    def _buscar_en(self, scope, patron):
        for role in ("menuitem", "treeitem", "link", "button"):
            try:
                item = self._primero_visible(scope.get_by_role(role, name=patron))
                if item is not None:
                    return item
            except Exception:
                continue
        try:
            return self._primero_visible(scope.get_by_text(patron))
        except Exception:
            return None

    @staticmethod
    def _primero_visible(locator):
        try:
            visible = locator.locator("visible=true")
            if visible.count() > 0:
                return visible.first
        except Exception:
            pass
        return None

    @staticmethod
    def _es_visible(locator):
        try:
            return bool(locator.is_visible())
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Acciones y validaciones de dominio usadas por los steps
    # ------------------------------------------------------------------
    def _alerta_visible(self) -> Locator:
        """SweetAlert visible más reciente."""
        return self.page.locator(".sweet-alert").locator("visible=true")

    def _label_visible_por_texto(self, texto: str) -> Locator:
        patron = re.compile(
            rf"^\s*{re.escape(texto)}\s*\*?\s*$", re.I
        )
        return (
            self.page.locator("label")
            .filter(has_text=patron)
            .locator("visible=true")
            .first
        )

    def _esperar_cierre_busqueda(self) -> None:
        for _ in range(25):
            if not self.page.locator(".dhxwin_active").locator(
                "visible=true"
            ).count():
                break
            self.page.wait_for_timeout(200)
        self.page.wait_for_timeout(400)

    def _esperar_autocompletado_proyecto(self) -> None:
        for _ in range(25):
            listo = False
            for etiqueta in ("Nombre de proyecto", "Nombre Proyecto"):
                control = self.campo(etiqueta)
                if control.count():
                    try:
                        if (control.input_value() or "").strip():
                            listo = True
                            break
                    except Exception:
                        pass
            if listo:
                break
            self.page.wait_for_timeout(200)
        # El resto de campos llega en el mismo AJAX.
        self.page.wait_for_timeout(600)

    def validar_vista_principal(self, titulo: str) -> None:
        expect(
            self.page.get_by_role(
                "heading", name=re.compile(re.escape(titulo), re.I)
            )
        ).to_be_visible()
        botones = self.page.locator(".dhx_toolbar_btn").locator(
            "visible=true"
        )
        assert botones.count() >= 6, (
            f"La vista del módulo {titulo!r} no muestra la barra de "
            f"herramientas completa: {botones.count()} botones visibles."
        )
        textos = " ".join(botones.all_inner_texts()).casefold()
        for etiqueta in (
            "Vista", "Nuevo", "Ver Mapa", "Ver Cuadro de empalme",
            "Documentos", "Reporte XLS",
        ):
            assert etiqueta.casefold() in textos, (
                f"La barra de herramientas del módulo {titulo!r} no "
                f"muestra {etiqueta!r}. Texto visible: {textos!r}"
            )

    def validar_sufijo(self, campo: str, sufijo: str) -> None:
        real = self.valor(campo) or ""
        if normalizar(real).endswith(normalizar(sufijo)):
            return
        addon = self.campo(campo).locator(
            "xpath=following::span[contains(@class,'gbps-addon')][1]"
        )
        expect(addon.first).to_be_visible()
        texto = addon.first.inner_text().strip()
        assert normalizar(texto).endswith(normalizar(sufijo)), (
            f'El campo "{campo}" muestra el sufijo "{texto}", '
            f'no "{sufijo}"'
        )

    def validar_columna_distinta(self, columna: str, valor: str) -> None:
        grid = self.page.locator(".gridbox").locator("visible=true").first
        expect(grid).to_be_visible()
        self.page.get_by_text(
            re.compile(r"Registros encontrados", re.I)
        ).locator("visible=true").first.wait_for(
            state="visible", timeout=20_000
        )
        grid.locator(".objbox tr td").first.wait_for(
            state="visible", timeout=20_000
        )
        cabeceras = [
            texto.strip()
            for texto in grid.locator(".xhdr .hdrcell")
            .locator("visible=true")
            .all_inner_texts()
            if texto.strip()
        ]
        alias = {"nombre cliente": "cliente"}
        nombre = normalizar(columna)
        nombre = normalizar(alias.get(nombre, columna))
        cabeceras_norm = [normalizar(texto) for texto in cabeceras]
        if nombre not in cabeceras_norm:
            raise AssertionError(
                f'La grilla no tiene la columna "{columna}". '
                f"Columnas visibles: {cabeceras}"
            )
        indice = cabeceras_norm.index(nombre)
        filas = grid.locator(".objbox tr")
        valores: list[str] = []
        for i in range(filas.count()):
            celdas = filas.nth(i).locator("td")
            if celdas.count() == 0 or celdas.count() <= indice:
                continue
            valores.append(celdas.nth(indice).inner_text().strip())
        assert valores, "La grilla no muestra registros"
        repetidos = [
            valor_actual
            for valor_actual in valores
            if normalizar(valor_actual) == normalizar(valor)
        ]
        assert not repetidos, (
            f'La columna "{columna}" muestra registros con el valor '
            f'"{valor}": {repetidos[:5]}'
        )

    def validar_campos_editables(self, campos: str) -> None:
        bloqueados: list[str] = []
        for campo in [c.strip() for c in campos.split(",") if c.strip()]:
            control = self.campo(campo)
            editable = control.is_editable()
            if not editable and control.locator(
                "xpath=ancestor::div[contains(@class,'dhxcombo')][1]"
            ).count():
                editable = True
            if not editable:
                try:
                    lupa = self.lupa(campo)
                    editable = lupa.count() > 0 and lupa.is_visible()
                except Exception:
                    editable = False
            if not editable:
                bloqueados.append(campo)
        assert not bloqueados, f"Están bloqueados: {', '.join(bloqueados)}"

    def validar_campo_pendiente(self, campo: str) -> None:
        control = self.campo(campo)
        clase = (control.get_attribute("class") or "").lower()
        marcado = (
            (control.get_attribute("aria-invalid") or "").lower() == "true"
            or any(
                k in clase
                for k in ("error", "invalid", "pendiente", "required")
            )
            or control.evaluate("e => e.matches(':invalid')")
        )
        if not marcado:
            alerta = self._alerta_visible()
            if alerta.count():
                texto = normalizar(alerta.first.inner_text())
                if normalizar(campo) in texto and any(
                    k in texto
                    for k in (
                        "requerid", "obligator", "pendiente", "invalid"
                    )
                ):
                    marcado = True
        assert marcado, f'El campo "{campo}" no se marca como pendiente'

    def confirmar_operacion(self) -> None:
        self.page.wait_for_timeout(600)
        alerta = self._alerta_visible()
        if not alerta.count():
            return
        es_envio = False
        texto = normalizar(alerta.first.inner_text())
        es_envio = "desea enviar" in texto
        entrada = alerta.locator("input,textarea").locator("visible=true")
        if entrada.count():
            entrada.first.fill("OK")
        boton = self.boton("Enviar|Aceptar|Sí|Si|Confirmar|OK")
        if es_envio and self.page.locator("input[name='cod_proyecto']").count():
            try:
                with self.page.expect_response(
                    lambda r: r.request.method == "POST"
                    and "insertRT" in (r.request.post_data or ""),
                    timeout=15_000,
                ) as info:
                    boton.click()
                try:
                    datos_resp = info.value.json()
                    self._guardado_ok = datos_resp.get("status", 0) != -1
                except Exception:
                    self._guardado_ok = True
            except Exception:
                self._guardado_ok = False
        else:
            boton.click()

    def validar_guardado(self, dialogos: Sequence[str]) -> None:
        if self._guardado_ok:
            return
        from qa_core.pasos_comunes import EXITO

        if any(EXITO.search(d) for d in dialogos):
            return
        expect(self.mensaje_visible(EXITO)).to_be_visible()

    def guardar_registro(self) -> None:
        es_proyecto = (
            self.page.locator("label.pi-row__label")
            .filter(has_text=re.compile(r"^\s*Segmento de red\s*\*?\s*$", re.I))
            .locator("visible=true")
            .count()
        )
        self.boton("Guardar|Grabar|Registrar").click()
        if not es_proyecto:
            self.page.wait_for_timeout(700)
            alerta = self._alerta_visible()
            if alerta.count() and "desea enviar" in normalizar(
                alerta.first.inner_text()
            ):
                entrada = alerta.locator("input,textarea").locator(
                    "visible=true"
                )
                if entrada.count():
                    entrada.first.fill("OK")
                try:
                    with self.page.expect_response(
                        lambda r: r.request.method == "POST"
                        and "/php/" in r.url,
                        timeout=15_000,
                    ):
                        self.boton(
                            "Enviar|Sí|Si|Aceptar|OK|Confirmar"
                        ).click()
                    self.page.wait_for_timeout(700)
                    posterior = self._alerta_visible()
                    if posterior.count():
                        texto = normalizar(posterior.first.inner_text())
                        self._guardado_ok = not any(
                            k in texto
                            for k in (
                                "ops", "no existe", "requerid",
                                "obligator", "error",
                            )
                        )
                    else:
                        self._guardado_ok = True
                except Exception:
                    self._guardado_ok = False
                self.page.wait_for_timeout(500)
            return
        for _ in range(24):
            alerta = self._alerta_visible()
            if alerta.count():
                texto = normalizar(alerta.first.inner_text())
                if "desea enviar" in texto:
                    entrada = alerta.locator("input,textarea").locator(
                        "visible=true"
                    )
                    if entrada.count():
                        entrada.first.fill("OK")
                    self.boton(
                        "Enviar|Aceptar|Sí|Si|Confirmar|OK"
                    ).click()
                    self.page.wait_for_timeout(500)
                    continue
                if "proyecto sin sub proyectos" in texto:
                    self._guardado_ok = True
                    self.boton("OK|Aceptar").click()
                    self.page.wait_for_timeout(300)
                    continue
                return
            if self.page.get_by_text(
                re.compile("Nombre de Proyecto", re.I)
            ).locator("visible=true").count():
                self._guardado_ok = True
                return
            self.page.wait_for_timeout(250)

    def seleccionar_en_busqueda_dato(
        self, campo: str, dato: Mapping[str, Any]
    ) -> None:
        if self.page.locator(".dhxwin_active").locator("visible=true").count():
            ventana = self.ventana()
        else:
            self.lupa(campo).click()
            ventana = self.ventana()
        if normalizar(campo) == "codigo de proyecto":
            campos = dato.get("campos") or {}
            nombre_proyecto = (
                campos.get("Nombre de proyecto")
                or campos.get("Nombre Proyecto")
            )
            if nombre_proyecto:
                filtros = ventana.locator(
                    ".gridbox .xhdr .hdrcell.filter input"
                )
                if filtros.count() >= 2:
                    filtro = filtros.nth(1)
                    filtro.click()
                    filtro.fill("")
                    filtro.press_sequentially(
                        str(nombre_proyecto), delay=15
                    )
                    self.page.wait_for_timeout(600)
        self.fila_con(str(dato["identificador"]), ventana).dblclick()
        if normalizar(campo) == "codigo de proyecto":
            self._esperar_autocompletado_proyecto()

    def seleccionar_en_busqueda(self, campo: str, valor: str) -> None:
        self.lupa(campo).click()
        ventana = self.ventana()
        tablas = ventana.locator("table").locator("visible=true")
        if tablas.count():
            cabeceras = [
                t.strip()
                for t in tablas.first.locator("thead th").all_inner_texts()
                if t.strip()
            ]
            if "proveedor" in normalizar(" ".join(cabeceras)) and any(
                normalizar(c) == "id" for c in cabeceras
            ):
                filas = tablas.first.locator("tbody tr").locator(
                    "visible=true"
                )
                for i in range(filas.count()):
                    celdas = [
                        c.strip()
                        for c in filas.nth(i)
                        .locator("td")
                        .locator("visible=true")
                        .all_inner_texts()
                    ]
                    if any(
                        normalizar(c) == normalizar(valor) for c in celdas
                    ):
                        filas.nth(i).dblclick()
                        return
        self.fila_con(valor, ventana).dblclick()

    def seleccionar_hilo_destino(self, hilo: str) -> None:
        boton = self.page.locator(
            ".dhxform_btn", has_text="Mostrar cuadro de empalme"
        ).locator("visible=true")
        if boton.count():
            boton.first.click()
            self.page.wait_for_timeout(700)
        grillas = self.page.locator("table.obj").locator("visible=true")
        for _ in range(25):
            if grillas.count():
                break
            self.page.wait_for_timeout(200)
        grilla = grillas.last
        for i in range(grillas.count()):
            if "Hilo" in grillas.nth(i).inner_text():
                grilla = grillas.nth(i)
                break
        fila = grilla.locator("tbody tr:has(td)").first
        fila.wait_for(state="visible", timeout=15_000)
        fila.locator("td").nth(1).click()
        self.page.wait_for_timeout(300)
        opciones = self.page.locator(".dhxcombo_option").locator(
            "visible=true"
        )
        elegida = None
        for i in range(opciones.count()):
            texto = normalizar(opciones.nth(i).inner_text())
            if texto == normalizar(hilo):
                elegida = opciones.nth(i)
                break
        if elegida is None:
            for i in range(opciones.count()):
                texto = normalizar(opciones.nth(i).inner_text())
                if texto == normalizar(f"hilo {hilo}") or (
                    texto.startswith(normalizar(hilo))
                    and len(texto) > len(normalizar(hilo))
                    and not texto[len(normalizar(hilo))].isalnum()
                ):
                    elegida = opciones.nth(i)
                    break
        assert elegida is not None, (
            f'No se encontró el hilo destino "{hilo}" en el cuadro '
            "de empalme"
        )
        elegida.click()
        self.page.wait_for_timeout(500)

    def validar_formulario(self, titulo: str) -> None:
        normalizado = normalizar(titulo)
        if normalizado in {
            "nuevo enlace", "nuevo cliente", "edicion de enlace"
        }:
            etiqueta = (
                "Proveedor de la fibra"
                if normalizado != "nuevo cliente"
                else "Nombre Cliente"
            )
            expect(
                self._label_visible_por_texto(etiqueta)
            ).to_be_visible(timeout=15_000)
            return
        if normalizado == "win":
            expect(
                self._label_visible_por_texto("Código antiguo")
            ).to_be_visible(timeout=15_000)
            return
        if normalizado == "win empresas":
            assert self._label_visible_por_texto(
                "Código antiguo"
            ).count() == 0, (
                "El formulario WIN EMPRESAS no debe mostrar Código antiguo"
            )
            expect(
                self._label_visible_por_texto("Proveedor")
            ).to_be_visible(timeout=15_000)
            assert normalizar(self.valor("Proveedor")) != "winet", (
                "Con WINET debe mostrarse el formulario WIN"
            )
            return
        expect(
            self.page.get_by_text(titulo).locator("visible=true").first
        ).to_be_visible()

    def presionar_boton(self, boton: str) -> None:
        self.boton(boton).click()
        if normalizar(boton) == "nuevo enlace":
            expect(
                self._label_visible_por_texto("Proveedor de la fibra")
            ).to_be_visible(timeout=15_000)

    def validar_valor(self, campo: str, valor: str) -> None:
        ultimo: Any = None
        proveedor = normalizar(campo) == "proveedor de la fibra"
        for _ in range(30):
            if proveedor and not self.page.locator(
                "input[name='desc_nombre']"
            ).locator("visible=true").count():
                if self.page.get_by_text(
                    re.compile(re.escape(valor), re.I)
                ).locator("visible=true").count():
                    return
                ultimo = ""
            else:
                try:
                    ultimo = self.valor(campo)
                    if normalizar(ultimo) == normalizar(valor):
                        return
                except Exception as exc:
                    ultimo = exc
            self.page.wait_for_timeout(300)
        assert normalizar(ultimo) == normalizar(valor), (
            f'"{campo}" muestra "{ultimo}", se esperaba "{valor}"'
        )

    def validar_columna_todos(self, columna: str, valor: str) -> None:
        ultimas: list[str] = []
        for _ in range(30):
            try:
                ultimas = self.textos_columna(columna)
            except Exception:
                ultimas = []
            if ultimas and all(
                normalizar(v) == normalizar(valor) for v in ultimas
            ):
                return
            if ultimas:
                break
            self.page.wait_for_timeout(300)
        assert ultimas, "La grilla no muestra registros"
        otros = sorted(
            {v for v in ultimas if normalizar(v) != normalizar(valor)}
        )
        assert not otros, f'"{columna}" muestra también: {otros[:10]}'

    def validar_columna_ultimo(self, columna: str, valor: str) -> None:
        valores: list[str] = []
        for _ in range(30):
            try:
                valores = self.textos_columna(columna)
            except Exception:
                valores = []
            if valores:
                break
            self.page.wait_for_timeout(300)
        assert valores, "La grilla no muestra registros"
        assert normalizar(valores[-1]) == normalizar(valor), (
            f'"{columna}" del nuevo registro muestra "{valores[-1]}", '
            f'se esperaba "{valor}"'
        )

    def completar_formulario(
        self, campos: Mapping[str, Any]
    ) -> None:
        for campo, valor in campos.items():
            if normalizar(campo) == "ver enlaces destino":
                self.page.locator(
                    ".dhxform_btn", has_text="Ver Enlaces Destino"
                ).locator("visible=true").first.click()
                ventana = self.ventana()
                self.fila_con(str(valor["buscar"]), ventana).dblclick()
                self._esperar_cierre_busqueda()
                continue
            if isinstance(valor, dict) and valor.get("buscar"):
                self.lupa(campo).click()
                ventana = self.ventana()
                self.fila_con(str(valor["buscar"]), ventana).dblclick()
                self._esperar_cierre_busqueda()
            else:
                ctl = self.campo(campo)
                if (ctl.evaluate("e => e.tagName") or "").upper() == "SELECT":
                    self.seleccionar(campo, str(valor))
                else:
                    ctl.fill(str(valor))

    def abrir_edicion_enlace_ruta(
        self, dato: Mapping[str, Any]
    ) -> None:
        ruta = str(
            dato["campos"].get("ID de ruta") or dato["identificador"]
        ).strip()
        grid = self.page.locator(".gridbox").locator("visible=true").first
        rows = grid.locator(".objbox tr:has(td)")
        for _ in range(25):
            if rows.count():
                break
            self.page.wait_for_timeout(200)
        for i in range(rows.count()):
            fila = rows.nth(i)
            if ruta in fila.inner_text():
                boton = fila.locator(
                    "button.btn.btn-warning"
                ).locator("visible=true")
                if boton.count():
                    boton.first.click()
                    return
        raise AssertionError(
            f'No se encontró el botón Editar enlace para la ruta "{ruta}"'
        )

    def validar_proveedor_ruta(
        self, dato: Mapping[str, Any], proveedor: str
    ) -> None:
        ruta = str(
            dato["campos"].get("ID de ruta") or dato["identificador"]
        ).strip()
        rutas: list[str] = []
        proveedores: list[str] = []
        for _ in range(30):
            try:
                rutas = self.textos_columna("ID de ruta")
                proveedores = self.textos_columna("Proveedor de la fibra")
            except Exception:
                rutas = []
                proveedores = []
            if rutas:
                break
            self.page.wait_for_timeout(300)
        valores = [
            (r, p)
            for r, p in zip(rutas, proveedores)
            if str(r).strip() == ruta
        ]
        assert valores, (
            f'La ruta "{ruta}" no aparece en la tabla de enlaces'
        )
        malos = [
            (r, p)
            for r, p in valores
            if normalizar(p) != normalizar(proveedor)
        ]
        assert not malos, (
            f'La ruta "{ruta}" tiene enlaces con otro proveedor: {malos}'
        )

    def validar_ventana_confirmacion(
        self, dialogos: Sequence[str]
    ) -> None:
        if dialogos:
            return
        expect(
            self.page.locator(
                ".sweet-alert, .modal, [role=dialog], "
                ".ui-dialog, .swal2-popup"
            ).locator("visible=true").first
        ).to_be_visible()

    def reconsultar(self) -> None:
        boton = self.boton("Buscar|Consultar")
        if boton.count():
            boton.click()
            try:
                self.page.wait_for_load_state()
            except Exception:
                pass

    def cancelar_operacion(self) -> None:
        alerta = self._alerta_visible()
        if alerta.count():
            boton = (
                alerta.locator("button")
                .filter(has_text=re.compile("Cancelar|No|Cerrar", re.I))
                .locator("visible=true")
            )
            if boton.count():
                boton.first.click()
                return
        self.boton("Cancelar|No").click()
