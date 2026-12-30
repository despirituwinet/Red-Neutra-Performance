import { errors, type Locator } from '@playwright/test';
import { BasePage, exacto } from './BasePage';

type Nivel = { enlace: Locator; hijos: Locator };

export class MenuPage extends BasePage {
  async ingresar(segmentos: string[]): Promise<boolean> {
    if (!segmentos.length) return false;
    let menu = this.page.locator('#mainmenu');
    if (!(await menu.count()) && !exacto('WincoreH').test(segmentos[0])) return false;
    const primero = menu.locator(':scope > li > a').filter({ hasText: exacto(segmentos[0]) }).first();
    try {
      // WincoreH deja el contenedor vacío mientras carga las opciones después del login.
      await primero.waitFor({ state: 'attached', timeout: 8_000 });
    } catch (error) {
      if (error instanceof errors.TimeoutError) return false;
      throw error;
    }
    const niveles: Nivel[] = [];
    for (const segmento of segmentos) {
      const enlace = menu.locator(':scope > li > a').filter({ hasText: exacto(segmento) }).first();
      if (!(await enlace.count())) return false;
      const hijos = enlace.locator('xpath=..').locator(':scope > ul');
      niveles.push({ enlace, hijos });
      menu = hijos;
    }

    for (let intento = 0; ; intento++) {
      try {
        for (const nivel of niveles.slice(0, -1)) await this.desplegar(nivel);
        await niveles[niveles.length - 1].enlace.click({ timeout: 4_000 });
        return true;
      } catch (error) {
        if (!(error instanceof errors.TimeoutError) || intento === 1) {
          throw new Error('No se pudo abrir el menú «' + segmentos.join(' > ') + '».', { cause: error });
        }
        // El desplazamiento de la página puede cerrar un menú que depende del cursor.
        await niveles[0].enlace.scrollIntoViewIfNeeded();
      }
    }
  }

  private async desplegar({ enlace, hijos }: Nivel): Promise<void> {
    await enlace.hover({ timeout: 4_000 });
    try {
      await hijos.waitFor({ state: 'visible', timeout: 600 });
    } catch (error) {
      if (!(error instanceof errors.TimeoutError)) throw error;
      await enlace.click({ timeout: 4_000 });
      await hijos.waitFor({ state: 'visible', timeout: 4_000 });
    }

    // En los submenús laterales, entrar por la fila del padre antes de bajar al destino.
    // Así el puntero no activa otra rama del menú mientras se desplaza.
    const [padre, panel] = await Promise.all([enlace.boundingBox(), hijos.boundingBox()]);
    if (!padre || !panel || panel.x < padre.x + padre.width - 8) return;
    const y = padre.y + padre.height / 2;
    if (y >= panel.y && y < panel.y + panel.height) {
      await this.page.mouse.move(panel.x + Math.min(8, panel.width / 2), y);
    }
  }
}
