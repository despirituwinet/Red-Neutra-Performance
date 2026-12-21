# -*- coding: utf-8 -*-
"""Pasos propios de este proyecto.

Los steps solo orquestan el Page Object (`Pantalla`). Toda interacción con
Playwright, incluidas esperas y alertas, vive en `pages.py`.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from qa_core import datos
from qa_core.pasos_comunes import paso

if TYPE_CHECKING:  # solo para type checking; evita un import circular en runtime
    from pages import Pantalla


@paso('se muestra la vista principal del módulo "{titulo}"')
def vista_principal_modulo(pantalla: Pantalla, titulo: str) -> None:
    pantalla.validar_vista_principal(titulo)


@paso('el campo "{campo}" muestra el sufijo "{sufijo}"')
def muestra_sufijo(pantalla: Pantalla, campo: str, sufijo: str) -> None:
    pantalla.validar_sufijo(campo, sufijo)


@paso('la grilla muestra únicamente registros con "{columna}" distinto de "{valor}"')
def grilla_distinto(
    pantalla: Pantalla, columna: str, valor: str
) -> None:
    pantalla.validar_columna_distinta(columna, valor)


@paso('los campos "{campos}" se muestran editables')
def campos_editables(pantalla: Pantalla, campos: str) -> None:
    pantalla.validar_campos_editables(campos)


@paso('el campo "{campo}" se marca como pendiente de completar')
def campo_pendiente(pantalla: Pantalla, campo: str) -> None:
    pantalla.validar_campo_pendiente(campo)


@paso("confirmo la operación")
def confirmo(pantalla: Pantalla) -> None:
    pantalla.confirmar_operacion()


@paso("el registro se guarda correctamente")
def guardado_ok(
    pantalla: Pantalla, dialogos: Sequence[str]
) -> None:
    pantalla.validar_guardado(dialogos)


@paso("guardo el registro")
def guardo(pantalla: Pantalla) -> None:
    pantalla.guardar_registro()


@paso('selecciono en la búsqueda del campo "{campo}" el valor del dato "{nombre}"')
def elijo_en_busqueda_dato(
    pantalla: Pantalla,
    settings: Any,
    memoria: Any,
    campo: str,
    nombre: str,
) -> None:
    dato = datos.cargar_dato_completo(settings.proyecto_dir, nombre)
    pantalla.seleccionar_en_busqueda_dato(campo, dato)


@paso('selecciono en la búsqueda del campo "{campo}" el valor "{valor}"')
def elijo_en_busqueda(
    pantalla: Pantalla, campo: str, valor: str
) -> None:
    pantalla.seleccionar_en_busqueda(campo, valor)


@paso('selecciono el hilo destino "{hilo}" en el cuadro de empalme')
def selecciono_hilo_cuadro_empalme(
    pantalla: Pantalla, hilo: str
) -> None:
    pantalla.seleccionar_hilo_destino(hilo)


@paso('se muestra el formulario "{titulo}"')
def formulario(pantalla: Pantalla, titulo: str) -> None:
    pantalla.validar_formulario(titulo)


@paso('presiono el botón "{boton}"')
def presiono_boton(pantalla: Pantalla, boton: str) -> None:
    pantalla.presionar_boton(boton)


@paso('el campo "{campo}" muestra el valor "{valor}"')
def muestra_valor(
    pantalla: Pantalla, campo: str, valor: str
) -> None:
    pantalla.validar_valor(campo, valor)


@paso('la columna "{columna}" de los registros muestra "{valor}"')
def columna_todos(
    pantalla: Pantalla, columna: str, valor: str
) -> None:
    pantalla.validar_columna_todos(columna, valor)


@paso('la columna "{columna}" del nuevo registro muestra "{valor}"')
def columna_ultimo(
    pantalla: Pantalla, columna: str, valor: str
) -> None:
    pantalla.validar_columna_ultimo(columna, valor)


@paso('completo el formulario con los datos "{nombre}"')
def completo_formulario(
    pantalla: Pantalla, settings: Any, nombre: str
) -> None:
    campos = datos.cargar_dato(settings.proyecto_dir, nombre)
    pantalla.completar_formulario(campos)


@paso('presiono el botón "Editar enlace" de la ruta del dato "{nombre}"')
def editar_enlace_de_ruta(
    pantalla: Pantalla, settings: Any, nombre: str
) -> None:
    dato = datos.cargar_dato_completo(settings.proyecto_dir, nombre)
    pantalla.abrir_edicion_enlace_ruta(dato)


@paso('la ruta del dato "{nombre}" muestra el proveedor "{proveedor}" en todos sus enlaces')
def ruta_muestra_proveedor(
    pantalla: Pantalla,
    settings: Any,
    nombre: str,
    proveedor: str,
) -> None:
    dato = datos.cargar_dato_completo(settings.proyecto_dir, nombre)
    pantalla.validar_proveedor_ruta(dato, proveedor)


@paso("se muestra la ventana de confirmación")
def ventana_confirmacion(
    pantalla: Pantalla, dialogos: Sequence[str]
) -> None:
    pantalla.validar_ventana_confirmacion(dialogos)


@paso('reconsulto el registro y capturo evidencia "{nombre}"')
def reconsulto(
    pantalla: Pantalla, evidencia: Any, nombre: str
) -> None:
    pantalla.reconsultar()
    evidencia.captura(nombre)


@paso("cancelo la operación")
def cancelo(pantalla: Pantalla) -> None:
    pantalla.cancelar_operacion()
