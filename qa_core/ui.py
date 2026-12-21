"""Page object genérico para aplicaciones web de formularios (WincoreH y similares).

Busca los elementos por lo que ve el usuario (etiqueta, texto del botón, mensaje), no por ids,
para que los mismos pasos Gherkin sirvan en cualquier módulo. Si una pantalla necesita un
selector especial, se sobreescribe el método en proyectos/<proyecto>/pages.py (clase Pantalla).
"""
from __future__ import annotations

import re
import unicodedata

from playwright.sync_api import Locator, Page, expect

TIMEOUT = 10_000
PLACEHOLDER = re.compile(r"^\s*(--|seleccion|select)", re.I)


def normalizar(txt: str) -> str:
    """Minúsculas, sin tildes ni espacios repetidos (para comparar textos de la UI)."""
    t = unicodedata.normalize("NFKD", txt or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip().lower()


def lista(valor: str) -> list[str]:
    """'A, B y C' -> ['A', 'B', 'C'] (respeta paréntesis como 'Respaldo (Backup)')."""
    partes = re.split(r",\s*|\s+y\s+(?![^()]*\))", valor)
    return [p.strip().strip('"') for p in partes if p.strip()]


class Pantalla:
    def __init__(self, page: Page, settings):
        self.page = page
        self.s = settings

    # ---------- navegación ----------
    def ingresar(self, ruta_menu: list[str]):
        self.page.goto(self.s.url_inicio)
        self.login_si_corresponde()

        # Intentar cargar el mapa de página (JSON generado por el análisis de HTML)
        mapa = None
        try:
            from qa_core.mapa import Mapa
            ruta_mapa = self.s.proyecto_dir / "mapa_pagina.json" if hasattr(self.s, "proyecto_dir") else None
            mapa = Mapa(ruta_mapa)
        except Exception:
            pass

        for i, segmento in enumerate(ruta_menu):
            ultimo = i == len(ruta_menu) - 1
            usado = False

            # 1. Intentar con el mapa (sin IA, sin gastar tokens)
            if mapa:
                info = mapa.buscar(segmento)
                if info and info.get("selector"):
                    try:
                        self.page.locator(info["selector"]).first.click(timeout=TIMEOUT if ultimo else 3_000)
                        usado = True
                    except Exception:
                        usado = False

            # 2. Si no está en el mapa o falló, buscar con Playwright (comportamiento original)
            if not usado:
                el = self.texto_clicable(segmento)
                try:
                    el.click(timeout=TIMEOUT if ultimo else 3_000)
                except Exception:
                    if ultimo:
                        raise AssertionError(f'No se encontró la opción de menú "{segmento}"')

    def login_si_corresponde(self):
        clave = self.page.locator("input[type=password]").first
        try:
            clave.wait_for(state="visible", timeout=3_000)
        except Exception:
            return  # ya hay sesión o la app no pide login
        if not self.s.usuario or not self.s.clave:
            raise AssertionError("La app pide login y no hay credenciales (APP_USER / APP_PASSWORD).")
        usuario = self.page.locator(
            "input:not([type=password]):not([type=hidden]):not([type=checkbox])").first
        usuario.fill(self.s.usuario)
        clave.fill(self.s.clave)
        self.boton("Ingresar|Iniciar sesión|Entrar|Login|Aceptar").click()
        self.page.wait_for_load_state()

    def texto_clicable(self, texto: str) -> Locator:
        exacto = re.compile(rf"^\s*{re.escape(texto)}\s*$", re.I)
        lit = "concat('" + texto.replace("'", "', \"'\", '") + "', '')"
        # texto propio del elemento: sirve para menús cuyo contenedor también incluye el submenú
        propio = self.page.locator(f"xpath=//*[normalize-space(text())={lit}]")
        return self.page.get_by_role("link", name=exacto).or_(
            self.page.get_by_role("menuitem", name=exacto)).or_(
            self.page.get_by_text(exacto)).or_(propio).locator("visible=true").first

    # ---------- elementos ----------
    def boton(self, nombre: str, dentro: Locator | None = None) -> Locator:
        """Botón por su texto visible. `nombre` admite alternativas separadas por '|'."""
        raiz = dentro or self.page
        nombres = [n.strip() for n in nombre.split("|") if n.strip()]
        alt = "|".join(re.escape(n) for n in nombres)
        rx = re.compile(rf"^\W*\s*({alt})\s*$", re.I)
        css = ",".join(f'input[type=button][value="{n}" i],input[type=submit][value="{n}" i]'
                       for n in nombres)
        return raiz.get_by_role("button", name=rx).or_(raiz.locator(css)).locator("visible=true").first

    def etiqueta(self, campo: str) -> Locator:
        rx = re.compile(rf"^\s*{re.escape(campo)}\s*\*?\s*:?\s*\*?\s*$", re.I)
        return self.page.locator("label,legend,th,span,td").filter(has_text=rx).locator("visible=true").first

    def campo(self, campo: str) -> Locator:
        """Control (input/select/textarea) asociado a la etiqueta visible."""
        rx = re.compile(rf"^\s*{re.escape(campo)}\s*\*?\s*:?", re.I)
        por_label = self.page.get_by_label(rx)
        cercano = self.etiqueta(campo).locator(
            "xpath=following::*[self::input or self::select or self::textarea][1]")
        return por_label.or_(cercano).locator("visible=true").first

    def campo_visible(self, campo: str) -> bool:
        try:
            return self.etiqueta(campo).is_visible() and self.campo(campo).is_visible()
        except Exception:
            return False

    def es_obligatorio(self, campo: str) -> bool:
        lbl = self.etiqueta(campo)
        texto = lbl.inner_text()
        if "*" in texto:
            return True
        ctl = self.campo(campo)
        return (ctl.get_attribute("required") is not None
                or (ctl.get_attribute("aria-required") or "").lower() == "true"
                or "obligatorio" in (ctl.get_attribute("class") or "").lower())

    def opciones(self, campo: str) -> list[str]:
        ctl = self.campo(campo)
        if (ctl.evaluate("e => e.tagName") or "").upper() == "SELECT":
            textos = ctl.locator("option").all_inner_texts()
        else:  # lista desplegable no nativa
            ctl.click()
            textos = self.page.get_by_role("option").locator("visible=true").all_inner_texts()
        return [t.strip() for t in textos if t.strip() and not PLACEHOLDER.match(t)]

    def seleccionar(self, campo: str, opcion: str):
        ctl = self.campo(campo)
        if (ctl.evaluate("e => e.tagName") or "").upper() == "SELECT":
            disponibles = ctl.locator("option").all_inner_texts()
            elegida = next((o for o in disponibles if normalizar(o) == normalizar(opcion)), None)
            if elegida is None:
                raise AssertionError(f'El campo "{campo}" no tiene la opción "{opcion}". Opciones: {disponibles}')
            ctl.select_option(label=elegida)
        else:
            ctl.click()
            self.page.get_by_role("option", name=re.compile(rf"^\s*{re.escape(opcion)}\s*$", re.I)).first.click()

    def seleccionar_distinta(self, campo: str, opcion: str) -> str:
        otras = [o for o in self.opciones(campo) if normalizar(o) != normalizar(opcion)]
        if not otras:
            raise AssertionError(f'El campo "{campo}" no tiene opciones distintas de "{opcion}"')
        self.seleccionar(campo, otras[0])
        return otras[0]

    def ingresar_valor(self, campo: str, valor: str):
        self.campo(campo).fill(str(valor))

    def valor(self, campo: str) -> str:
        ctl = self.campo(campo)
        if (ctl.evaluate("e => e.tagName") or "").upper() == "SELECT":
            return ctl.evaluate("e => e.options[e.selectedIndex] ? e.options[e.selectedIndex].text : ''")
        return ctl.input_value()

    def mensaje_visible(self, mensaje: str) -> Locator:
        return self.page.get_by_text(mensaje, exact=False).locator("visible=true").first

    def conteo_grilla(self) -> int:
        """Lee 'Registros encontrados: N' (o similar) y devuelve N."""
        rx = re.compile(r"(registros|resultados|total)[^0-9]{0,30}[\d.,\s]+", re.I)
        lbl = self.page.get_by_text(rx).locator("visible=true").first
        expect(lbl).not_to_have_text(re.compile(r":\s*0\s*$"), timeout=20_000)
        return int(re.sub(r"\D", "", lbl.inner_text().split(":")[-1]))

    def filas_grilla(self, dentro: Locator | None = None) -> Locator:
        return (dentro or self.page).locator("table tbody tr").locator("visible=true")

    # ---------- grilla y ventana emergente (lupa) ----------
    VENTANA = ("[role=dialog], .modal, .ui-dialog, .swal2-popup, .popup, .ventana, "
               ".x-window, .k-window, .bootbox")

    def ventana(self) -> Locator:
        """Ventana emergente visible más reciente (modal HTML)."""
        v = self.page.locator(self.VENTANA).locator("visible=true").last
        v.wait_for(state="visible", timeout=TIMEOUT)
        return v

    def fila_con(self, texto: str, dentro: Locator | None = None) -> Locator:
        fila = self.filas_grilla(dentro).filter(has_text=texto).first
        fila.wait_for(state="visible", timeout=TIMEOUT)
        return fila

    def textos_columna(self, columna: str | None = None, dentro: Locator | None = None) -> list[str]:
        raiz = dentro or self.page
        if columna is None:
            return [t.strip() for t in raiz.locator("table tbody tr td:first-child").locator("visible=true").all_inner_texts()]
        cab = [normalizar(t) for t in raiz.locator("table thead th, table tr:first-child th").locator("visible=true").all_inner_texts()]
        if normalizar(columna) not in cab:
            raise AssertionError(f'La tabla no tiene la columna "{columna}". Columnas: {cab}')
        i = cab.index(normalizar(columna)) + 1
        return [t.strip() for t in raiz.locator(f"table tbody tr td:nth-child({i})").locator("visible=true").all_inner_texts()]

    def cabeceras(self, dentro: Locator | None = None) -> list[str]:
        return [t.strip() for t in (dentro or self.page).locator("table thead th").locator("visible=true").all_inner_texts()]

    def lupa(self, campo: str) -> Locator:
        """Botón de búsqueda (lupa) junto al campo."""
        ctl = self.campo(campo)
        return ctl.locator(
            "xpath=following::*[self::button or self::a or self::img or self::span or self::i]"
            "[contains(translate(concat(@class,' ',@title,' ',@alt,' ',@id),'BUSCARLUPASEARCH','buscarlupasearch'),'busc')"
            " or contains(translate(concat(@class,' ',@title,' ',@alt,' ',@id),'BUSCARLUPASEARCH','buscarlupasearch'),'lupa')"
            " or contains(translate(concat(@class,' ',@title,' ',@alt,' ',@id),'BUSCARLUPASEARCH','buscarlupasearch'),'search')][1]")


# ---------------------------------------------------------------- resaltado para capturas
# Lista de elementos (Locator) que la captura debe marcar en rojo.
# Los pasos agregan aquí el elemento validado antes de que el plugin tome la captura.
FOCO: list = []


def resaltar(page):
    """Marca en rojo los elementos de FOCO (si los hay) antes de la captura."""
    try:
        page.evaluate("""() => {
            document.querySelectorAll('[data-qa-foco]').forEach(e => {
                e.style.outline = e.dataset.qaFocoPrev || '';
                e.removeAttribute('data-qa-foco');
                delete e.dataset.qaFocoPrev;
            });
        }""")
    except Exception:
        pass
    for el in FOCO:
        try:
            el.evaluate("""(e) => {
                e.dataset.qaFocoPrev = e.style.outline || '';
                e.dataset.qaFoco = '1';
                e.style.outline = '3px solid #e00000';
                e.scrollIntoView({block: 'center'});
            }""")
        except Exception:
            pass


def quitar_resaltado(page):
    """Quita el resaltado de los elementos marcados por resaltar()."""
    try:
        page.evaluate("""() => {
            document.querySelectorAll('[data-qa-foco]').forEach(e => {
                e.style.outline = e.dataset.qaFocoPrev || '';
                e.removeAttribute('data-qa-foco');
                delete e.dataset.qaFocoPrev;
            });
        }""")
    except Exception:
        pass