import { expect, type Locator, type Page } from '@playwright/test';

export const normalizar = (texto: string) => texto.normalize('NFKD')
  .replace(/\p{M}/gu, '').replace(/\s+/g, ' ').trim().toLowerCase();
export const escapar = (texto: string) => texto.replace(/[.*+?^$(){}|[\]\\]/g, '\\$&');
export const exacto = (texto: string) => new RegExp('^\\s*' + escapar(texto) + '\\s*$', 'i');
export const lista = (texto: string) => texto.split(/,\s*|\s+y\s+(?![^()]*\))/)
  .map(p => p.trim().replace(/^"|"$/g, '')).filter(Boolean);

export class BasePage {
  constructor(public readonly page: Page) {}

  boton(nombres: string): Locator {
    const opciones = nombres.split('|').map(n => escapar(n.trim())).join('|');
    return this.page.getByRole('button', { name: new RegExp('^\\W*\\s*(' + opciones + ')\\s*$', 'i') })
      .filter({ visible: true }).first();
  }

  textoClicable(texto: string): Locator {
    const name = exacto(texto);
    const literal = "concat(" + texto.split("'").map(p => "'" + p + "'").join(", \"'\", ") + ", '')";
    const textoPropio = this.page.locator('xpath=//*[normalize-space(text())=' + literal + ']');
    return this.page.getByRole('link', { name }).or(this.page.getByRole('menuitem', { name }))
      .or(this.page.getByText(name)).or(textoPropio).filter({ visible: true }).first();
  }

  texto(texto: string | RegExp): Locator {
    return this.page.getByText(texto).filter({ visible: true }).first();
  }

  filas(raiz: Page | Locator = this.page): Locator {
    return raiz.locator('table tbody tr').filter({ visible: true });
  }

  cabeceras(raiz: Page | Locator = this.page): Locator {
    return raiz.locator('table thead th').filter({ visible: true });
  }

  async columna(nombre?: string, raiz: Page | Locator = this.page): Promise<string[]> {
    const cabeceras = await this.cabeceras(raiz).allInnerTexts();
    const indice = nombre ? cabeceras.findIndex(c => normalizar(c) === normalizar(nombre)) : 0;
    expect(indice, 'Columna en la grilla: ' + nombre).toBeGreaterThanOrEqual(0);
    return this.filas(raiz).locator('td:nth-child(' + (indice + 1) + ')')
      .filter({ visible: true }).allInnerTexts();
  }
}
