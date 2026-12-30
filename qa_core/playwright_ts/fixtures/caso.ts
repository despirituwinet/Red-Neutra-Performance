import { test as base, type TestInfo } from '@playwright/test';
import { existsSync } from 'node:fs';
import { unlink, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { setTimeout } from 'node:timers/promises';
import { ProyectoPage } from '../pages/ProyectoPage';
import { acciones, type Paso } from './pasos';

type Caso = {
  id: string;
  titulo: string;
  pasos: Paso[];
  pendientes: string[];
};

const test = base.extend<{ proyectoPage: ProyectoPage }>({
  proyectoPage: async ({ page }, use) => {
    await use(new ProyectoPage(page, process.env.QA_PROYECTO_DIR || resolve(__dirname, '../../..')));
  },
});

test.beforeEach(async ({}, info) => {
  const pausa = process.env.QA_PAUSA;
  if (!pausa || !existsSync(pausa)) return;
  const inicioPausa = Date.now();
  info.setTimeout(0);
  try {
    await writeFile(pausa + '.ok', '');
    while (existsSync(pausa)) await setTimeout(250);
  } finally {
    await unlink(pausa + '.ok').catch(() => {});
    info.setTimeout(90_000 + Date.now() - inicioPausa);
  }
});

async function captura(pagina: ProyectoPage, info: TestInfo, nombre: string): Promise<void> {
  const imagen = await pagina.page.screenshot({ timeout: 5_000, animations: 'disabled' });
  await info.attach(nombre, { body: imagen, contentType: 'image/png' });
}

const observacion = new Set<Paso['accion']>(['ventana_confirmacion', 'ventana_aviso', 'mensaje', 'capturo_evidencia']);
const esDecision = (accion?: Paso['accion']) => accion === 'confirmo' || accion === 'cancelo';

export function casoQA(caso: Caso): void {
  test(caso.titulo, { tag: '@' + caso.id }, async ({ proyectoPage }, info) => {
    test.skip(!!caso.pendientes.length, 'Pendiente: ' + caso.pendientes.join(' · '));
    const contexto = {
      pagina: proyectoPage,
      captura: (nombre: string) => captura(proyectoPage, info, nombre),
    };
    try {
      for (const [indice, paso] of caso.pasos.entries()) {
        if (!observacion.has(paso.accion) && !esDecision(paso.accion)) {
          const siguiente = caso.pasos.slice(indice + 1).find(p => !observacion.has(p.accion))?.accion;
          proyectoPage.prepararConfirmacion(esDecision(siguiente) ? siguiente : undefined);
        }
        await test.step(paso.texto, async () => {
          await acciones[paso.accion](contexto, paso.parametros);
        });
      }
    } catch (error) {
      await captura(proyectoPage, info, 'Fallo final').catch(() => {});
      throw error;
    }
  });
}

export { test };
