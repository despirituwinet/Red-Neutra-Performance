import { errors, expect, type Locator, type Page } from '@playwright/test';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { normalizar } from './BasePage';
import { FormularioPage } from './FormularioPage';
import { LoginPage } from './LoginPage';
import { MenuPage } from './MenuPage';

type Elemento = { texto?: string; selector?: string };
export type Decision = 'confirmo' | 'cancelo';

export class AplicacionPage extends FormularioPage {
  readonly dialogos: string[] = [];
  private readonly login: LoginPage;
  private readonly mapa: Elemento[];
  private decisionSiguiente?: Decision;
  private decisionNativa?: Decision;

  constructor(page: Page, readonly proyecto: string) {
    super(page);
    this.login = new LoginPage(page);
    const ruta = resolve(proyecto, 'mapa_pagina.json');
    this.mapa = existsSync(ruta) ? JSON.parse(readFileSync(ruta, 'utf8')).elementos || [] : [];
    page.on('dialog', async dialog => {
      this.dialogos.push(dialog.message());
      if (dialog.type() === 'confirm') {
        // El navegador exige resolver el diálogo antes de completar el clic que lo abrió.
        this.decisionNativa = this.decisionSiguiente || 'cancelo';
        this.decisionSiguiente = undefined;
        if (this.decisionNativa === 'confirmo') {
          await dialog.accept();
          return;
        }
      }
      await dialog.dismiss();
    });
  }

  prepararConfirmacion(decision?: Decision): void {
    this.decisionSiguiente = decision;
    this.decisionNativa = undefined;
  }

  async responderConfirmacion(decision: Decision): Promise<void> {
    if (this.decisionNativa) {
      expect(this.decisionNativa, 'Respuesta del diálogo del navegador').toBe(decision);
      this.decisionNativa = undefined;
      return;
    }
    await this.boton(decision === 'confirmo' ? 'Aceptar|Sí|Si|Confirmar|OK' : 'Cancelar|No').click();
  }

  async ingresar(ruta: string): Promise<void> {
    const url = process.env.BASE_URL?.trim();
    if (!url && process.env.QA_EXIGIR_REAL === '1') {
      throw new Error('QA_BLOQUEADO: falta configurar BASE_URL en el runner.');
    }
    const demo = pathToFileURL(resolve(process.env.QA_CORE_DIR || resolve(this.proyecto, 'qa_core'), 'mock/index.html')).href;
    await this.login.abrir(url || demo, process.env.APP_USER || (url ? '' : 'demo'),
      process.env.APP_PASSWORD || (url ? '' : 'demo'));
    const segmentos = ruta.split('>').map(s => s.trim()).filter(Boolean);
    const selectorPara = (segmento: string) =>
      this.mapa.find(e => e.texto && normalizar(e.texto) === normalizar(segmento))?.selector;
    if (!segmentos.some(selectorPara) && await new MenuPage(this.page).ingresar(segmentos)) return;

    for (const [indice, segmento] of segmentos.entries()) {
      const selector = selectorPara(segmento);
      if (selector) {
        try {
          await this.page.locator(selector).first().click({ timeout: 3_000 });
          continue;
        } catch (error) {
          if (!(error instanceof errors.TimeoutError)) throw error;
        }
      }
      try {
        await this.textoClicable(segmento).click({ timeout: indice === segmentos.length - 1 ? 10_000 : 3_000 });
      } catch (error) {
        if (!(error instanceof errors.TimeoutError) || indice === segmentos.length - 1) throw error;
      }
    }
  }

  ventana(): Locator {
    return this.page.locator('[role=dialog],.modal,.ui-dialog,.swal2-popup,.popup,.ventana,.x-window,.k-window,.bootbox')
      .filter({ visible: true }).last();
  }

  async abrirBusqueda(campo: string): Promise<void> {
    await this.lupa(campo).click();
    await expect(this.ventana()).toBeVisible();
  }

  async elegirEnBusqueda(campo: string, valor: string): Promise<void> {
    await this.abrirBusqueda(campo);
    await this.filas(this.ventana()).filter({ hasText: valor }).first().dblclick();
  }

  async filtrar(campo: string, valor: string): Promise<void> {
    await this.escribir(campo, valor);
    await this.boton('Buscar|Filtrar|Consultar').click();
  }

  async conteoGrilla(): Promise<number> {
    const total = await this.texto(/(registros|resultados|total)[^0-9]{0,30}[\d.,\s]+/i).innerText();
    return Number(total.split(':').pop()?.replace(/\D/g, ''));
  }
}
