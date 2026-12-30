import { expect, type Locator } from '@playwright/test';
import { ProyectoPage } from '../pages/ProyectoPage';
import { escapar, lista, normalizar } from '../pages/BasePage';
import { leerDatos, type Consulta, type Dato } from './datos';

type Contexto = { pagina: ProyectoPage; captura: (nombre: string) => Promise<void> };
type Parametros = Record<string, string>;
type Accion = (contexto: Contexto, p: Parametros) => Promise<unknown>;

const exito = /(guardad|registrad|grabad|actualizad)\w*|correctamente|[eé]xito/i;
const guardado = (pagina: ProyectoPage) =>
  pagina.dialogos.some(d => exito.test(d) && !/^no\b/i.test(d.trim()));

function comparar(actual: string[], esperado: string[], modo: 'igual' | 'contiene' | 'excluye'): void {
  const reales = actual.map(normalizar);
  const esperados = esperado.map(normalizar);
  if (modo === 'igual') expect(reales.sort()).toEqual(esperados.sort());
  else if (modo === 'contiene') expect(reales).toEqual(expect.arrayContaining(esperados));
  else for (const item of esperados) expect(reales).not.toContain(item);
}

async function validarDatos(nombre: string): Promise<Dato> {
  const registro = await leerDatos<Dato>('registro', nombre);
  if (registro.consulta) await validarConsulta(registro.consulta);
  return registro;
}

async function validarConsulta(nombre: string): Promise<void> {
  const resultado = await leerDatos<Consulta>('consulta', nombre);
  expect(resultado.cumple, nombre + ': ' + resultado.total + ' frente a ' + resultado.esperado).toBe(true);
}

async function visible(locator: Locator, mostrar: boolean): Promise<void> {
  if (mostrar) await expect(locator).toBeVisible();
  else await expect(locator).toBeHidden();
}

async function grilla(pagina: ProyectoPage, columna: string, valor: string, igual: boolean): Promise<void> {
  const valores = (await pagina.columna(columna)).map(normalizar);
  if (igual) {
    expect(valores.length, 'La grilla no muestra registros').toBeGreaterThan(0);
    expect(valores.every(v => v === normalizar(valor))).toBe(true);
  } else {
    expect(valores).not.toContain(normalizar(valor));
  }
}

export const acciones = {
  ingresar_a: ({ pagina }, { ruta }) => pagina.ingresar(ruta),
  ingreso_modulo: ({ pagina }, { modulo }) => pagina.ingresar(modulo),
  presiono_boton: ({ pagina }, { boton }) => pagina.boton(boton).click(),
  presiono_boton_panel: ({ pagina }, { boton }) => pagina.boton(boton).click(),
  selecciono_opcion: ({ pagina }, { campo, opcion }) => pagina.seleccionar(campo, opcion),
  selecciono_desplegable: ({ pagina }, { campo, opcion }) => pagina.seleccionar(campo, opcion),
  selecciono_distinta: async ({ pagina }, { campo, opcion }) => {
    const alternativa = (await pagina.opciones(campo)).find(o => normalizar(o) !== normalizar(opcion));
    expect(alternativa, 'Opción distinta de ' + opcion + ' para ' + campo).toBeDefined();
    await pagina.seleccionar(campo, alternativa!);
  },
  ingreso_valor: ({ pagina }, { campo, valor }) => pagina.campo(campo).fill(valor),
  despliego: ({ pagina }, { campo }) => expect(pagina.campo(campo)).toBeVisible(),
  completo_formulario: async ({ pagina }, { nombre }) => {
    const campos = await leerDatos<Dato['campos']>('dato', nombre);
    for (const [campo, valor] of Object.entries(campos)) await pagina.escribir(campo, String(valor));
  },
  filtro: ({ pagina }, { campo, valor }) => pagina.filtrar(campo, valor),
  guardo: ({ pagina }) => pagina.boton('Guardar|Grabar|Registrar').click(),
  confirmo: ({ pagina }) => pagina.responderConfirmacion('confirmo'),
  cancelo: ({ pagina }) => pagina.responderConfirmacion('cancelo'),
  reconsulto: async ({ pagina, captura }, { nombre }) => {
    await pagina.boton('Buscar|Consultar').click();
    await pagina.page.waitForLoadState();
    await captura(nombre);
  },
  capturo_evidencia: ({ captura }, { nombre }) => captura(nombre),
  campo_se_muestra: ({ pagina }, { campo }) => visible(pagina.campo(campo), true),
  campo_no_se_muestra: ({ pagina }, { campo }) => visible(pagina.campo(campo), false),
  campos_no_se_muestran: async ({ pagina }, { campos }) => {
    for (const campo of lista(campos)) await visible(pagina.campo(campo), false);
  },
  campo_obligatorio: async ({ pagina }, { campo }) => expect(await pagina.obligatorio(campo), campo).toBe(true),
  campos_obligatorios: async ({ pagina }, { campos }) => {
    for (const campo of lista(campos)) expect(await pagina.obligatorio(campo), campo).toBe(true);
  },
  solo_opciones: async ({ pagina }, { campo, opciones }) => comparar(await pagina.opciones(campo), lista(opciones), 'igual'),
  solo_opciones_dato: async ({ pagina }, { campo, nombre }) => {
    const valor = (await leerDatos<Dato['campos']>('dato', nombre))[campo];
    expect(valor, 'Dato para ' + campo).toBeDefined();
    comparar(await pagina.opciones(campo), Array.isArray(valor) ? valor : lista(String(valor)), 'igual');
  },
  contiene_opciones: async ({ pagina }, { campo, opciones }) => comparar(await pagina.opciones(campo), lista(opciones), 'contiene'),
  no_contiene_opciones: async ({ pagina }, { campo, opciones }) => comparar(await pagina.opciones(campo), lista(opciones), 'excluye'),
  muestra_valor: async ({ pagina }, { campo, valor }) => {
    await expect.poll(async () => normalizar(await pagina.valor(campo))).toBe(normalizar(valor));
  },
  muestra_vacio: async ({ pagina }, { campo }) => expect((await pagina.valor(campo)).trim()).toBe(''),
  muestra_sufijo: async ({ pagina }, { campo, sufijo }) => {
    expect(normalizar(await pagina.valor(campo)).endsWith(normalizar(sufijo))).toBe(true);
  },
  campo_bloqueado: async ({ pagina }, { campo }) => expect(await pagina.bloqueado(campo), campo).toBe(true),
  campos_bloqueados: async ({ pagina }, { campos }) => {
    for (const campo of lista(campos)) expect(await pagina.bloqueado(campo), campo).toBe(true);
  },
  campos_editables: async ({ pagina }, { campos }) => {
    for (const campo of lista(campos)) expect(await pagina.bloqueado(campo), campo).toBe(false);
  },
  campo_pendiente: async ({ pagina }, { campo }) => expect(await pagina.pendiente(campo), campo).toBe(true),
  campos_pendientes: async ({ pagina }, { campos }) => {
    for (const campo of lista(campos)) expect(await pagina.pendiente(campo), campo).toBe(true);
  },
  mensaje: async ({ pagina }, { mensaje }) => {
    await expect.poll(async () => pagina.dialogos.some(d => normalizar(d).includes(normalizar(mensaje))) ||
      await pagina.texto(mensaje).isVisible()).toBe(true);
  },
  formulario: ({ pagina }, { titulo }) => expect(pagina.texto(titulo)).toBeVisible(),
  guardado_ok: async ({ pagina }) => {
    await expect.poll(async () => guardado(pagina) || await pagina.texto(exito).isVisible()).toBe(true);
  },
  no_guardado: async ({ pagina }) => {
    await expect(pagina.texto(exito)).toBeHidden();
    expect(guardado(pagina)).toBe(false);
  },
  ventana_confirmacion: async ({ pagina }) => {
    await expect.poll(async () => !!pagina.dialogos.length || await pagina.ventana().isVisible()).toBe(true);
  },
  sin_ventana_confirmacion: async ({ pagina }) => {
    await expect(pagina.ventana()).toBeHidden();
    expect(pagina.dialogos).toHaveLength(0);
  },
  ventana_aviso: async ({ pagina }) => {
    await expect.poll(async () => !!pagina.dialogos.length || await pagina.ventana().isVisible()).toBe(true);
  },
  boton_deshabilitado: ({ pagina }, { boton }) => expect(pagina.boton(boton)).toBeDisabled(),
  boton_habilitado: ({ pagina }, { boton }) => expect(pagina.boton(boton)).toBeEnabled(),
  valido_bd: (_contexto, { consulta }) => validarConsulta(consulta),
  grilla_vs_bd: async ({ pagina }, { consulta }) => {
    const { total } = await leerDatos<Consulta>('consulta', consulta);
    expect(await pagina.conteoGrilla()).toBe(Math.min(total, 1000));
  },
  grilla_igual: ({ pagina }, { columna, valor }) => grilla(pagina, columna, valor, true),
  grilla_distinto: ({ pagina }, { columna, valor }) => grilla(pagina, columna, valor, false),
  existe_registro: (_contexto, { nombre }) => validarDatos(nombre),
  existe_registro_dato: (_contexto, { nombre }) => validarDatos(nombre),
  doble_clic_dato: async ({ pagina }, { nombre }) => {
    const dato = await leerDatos<Dato>('registro', nombre);
    await pagina.filas().filter({ hasText: dato.identificador }).first().dblclick();
  },
  filtro_dato: async ({ pagina }, { campo, nombre }) => {
    const dato = await leerDatos<Dato>('registro', nombre);
    await pagina.filtrar(campo, String(dato.campos[campo] ?? dato.identificador));
  },
  abro_edicion: ({ pagina }) => pagina.boton('Editar|Modificar|Actualizar').click(),
  presiono: async ({ pagina }, { boton }) => {
    const control = pagina.boton(boton);
    await ((await control.count()) ? control : pagina.textoClicable(boton)).click();
  },
  selecciono_texto: ({ pagina }, { opcion }) => pagina.textoClicable(opcion).click(),
  seccion_filtros: ({ pagina }) => expect(pagina.texto(/^\s*filtros?\b/i)).toBeVisible(),
  botones_visibles: async ({ pagina }, { botones }) => {
    for (const boton of lista(botones)) await expect(pagina.boton(boton)).toBeVisible();
  },
  sin_ventana: ({ pagina }, { titulo }) => expect(pagina.texto(titulo)).toBeHidden(),
  campos_valores_dato: async ({ pagina }, { campos, nombre }) => {
    const dato = await leerDatos<Dato>('registro', nombre);
    for (const campo of lista(campos)) {
      expect(dato.campos[campo], campo).toBeDefined();
      await expect.poll(async () => normalizar(await pagina.valor(campo))).toBe(normalizar(String(dato.campos[campo])));
    }
  },
  columna_todos: ({ pagina }, { columna, valor }) => grilla(pagina, columna, valor, true),
  columna_ultimo: async ({ pagina }, { columna, valor }) => {
    const ultimo = (await pagina.columna(columna)).at(-1);
    expect(normalizar(ultimo || '')).toBe(normalizar(valor));
  },
  abro_busqueda: ({ pagina }, { campo }) => pagina.abrirBusqueda(campo),
  elijo_en_busqueda: ({ pagina }, { campo, valor }) => pagina.elegirEnBusqueda(campo, valor),
  elijo_en_busqueda_dato: async ({ pagina }, { campo, nombre }) => {
    const dato = await leerDatos<Dato>('registro', nombre);
    await pagina.elegirEnBusqueda(campo, dato.identificador);
  },
  ventana_solo_opciones: async ({ pagina }, { opciones }) => {
    comparar(await pagina.columna(undefined, pagina.ventana()), lista(opciones), 'igual');
  },
  ventana_sin_opciones: async ({ pagina }, { opciones }) => {
    comparar(await pagina.columna(undefined, pagina.ventana()), lista(opciones), 'excluye');
  },
  ventana_columnas: async ({ pagina }, { columnas }) => {
    comparar(await pagina.cabeceras(pagina.ventana()).allTextContents(), lista(columnas), 'contiene');
  },
  ventana_vs_bd: async ({ pagina }, { consulta }) => {
    const { total } = await leerDatos<Consulta>('consulta', consulta);
    expect(await pagina.filas(pagina.ventana()).count()).toBe(total);
  },
  ventana_sin_estados: async ({ pagina }, { estados }) => {
    for (const estado of lista(estados)) {
      await expect(pagina.filas(pagina.ventana()).filter({ hasText: new RegExp('\\b' + escapar(estado) + '\\b', 'i') }))
        .toHaveCount(0);
    }
  },
} satisfies Record<string, Accion>;

export type Paso = { accion: keyof typeof acciones; parametros: Parametros; texto: string };
