import { expect, type Locator } from '@playwright/test';
import { BasePage, escapar, exacto, normalizar } from './BasePage';

export class FormularioPage extends BasePage {
  etiqueta(nombre: string): Locator {
    const texto = new RegExp('^\\s*' + escapar(nombre) + '\\s*\\*?\\s*:?\\s*\\*?\\s*$', 'i');
    return this.page.locator('label,legend,th,span,td').filter({ hasText: texto })
      .filter({ visible: true }).first();
  }

  campo(nombre: string): Locator {
    const asociado = this.page.getByLabel(new RegExp('^\\s*' + escapar(nombre) + '(?:\\s*[*:])*\\s*$', 'i'));
    const cercano = this.etiqueta(nombre).locator('xpath=following::*[self::input or self::select or self::textarea][1]');
    return asociado.or(cercano).filter({ visible: true }).first();
  }

  async esSelect(campo: string): Promise<boolean> {
    return this.campo(campo).evaluate(e => e.tagName === 'SELECT');
  }

  async escribir(campo: string, valor: string): Promise<void> {
    if (await this.esSelect(campo)) await this.seleccionar(campo, valor);
    else await this.campo(campo).fill(valor);
  }

  async seleccionar(campo: string, opcion: string): Promise<void> {
    const control = this.campo(campo);
    if (await this.esSelect(campo)) {
      const opciones = await control.locator('option').allTextContents();
      const elegida = opciones.find(t => normalizar(t) === normalizar(opcion));
      expect(elegida, 'Opción ' + opcion + ' en ' + campo).toBeDefined();
      await control.selectOption({ label: elegida! });
    } else {
      const visible = this.page.getByRole('option', { name: exacto(opcion) }).filter({ visible: true }).first();
      if (!(await visible.isVisible())) await control.click();
      await visible.click();
    }
  }

  async opciones(campo: string): Promise<string[]> {
    const control = this.campo(campo);
    const nativo = await this.esSelect(campo);
    const disponibles = this.page.getByRole('option').filter({ visible: true });
    if (!nativo && !(await disponibles.first().isVisible())) await control.click();
    const textos = await (nativo ? control.locator('option') : disponibles).allTextContents();
    if (!nativo && await disponibles.first().isVisible()) await control.press('Escape');
    return textos.map(t => t.trim()).filter(t => t && !/^(--|seleccion|select)/i.test(t));
  }

  async valor(campo: string): Promise<string> {
    const control = this.campo(campo);
    if (await this.esSelect(campo)) return control.locator('option:checked').textContent().then(v => v || '');
    return control.inputValue();
  }

  async obligatorio(campo: string): Promise<boolean> {
    const control = this.campo(campo);
    await expect(control).toBeVisible();
    const etiqueta = this.etiqueta(campo);
    return (await etiqueta.isVisible() && (await etiqueta.innerText()).includes('*')) ||
      control.evaluate(e => e.matches('[required],[aria-required=true],.obligatorio'));
  }

  async bloqueado(campo: string): Promise<boolean> {
    const control = this.campo(campo);
    await expect(control).toBeVisible();
    return await control.isDisabled() || !(await control.isEditable());
  }

  pendiente(campo: string): Promise<boolean> {
    return this.campo(campo).evaluate(e => e.matches('[aria-invalid=true],:invalid') ||
      /error|invalid|pendiente|required/i.test(e.className.toString()));
  }

  lupa(campo: string): Locator {
    return this.campo(campo).locator('xpath=following::*[self::button or self::a or self::img or self::span or self::i]'
        + "[contains(translate(concat(@class,' ',@title,' ',@alt,' ',@id),'BUSCARLUPASEARCH','buscarlupasearch'),'busc')"
        + " or contains(translate(concat(@class,' ',@title,' ',@alt,' ',@id),'LUPA','lupa'),'lupa')"
        + " or contains(translate(concat(@class,' ',@title,' ',@alt,' ',@id),'SEARCH','search'),'search')][1]").first();
  }
}
