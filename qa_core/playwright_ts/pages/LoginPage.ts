import { errors } from '@playwright/test';
import { BasePage } from './BasePage';

export class LoginPage extends BasePage {
  async abrir(url: string, usuario: string, password: string): Promise<void> {
    await this.page.goto(url);
    const clave = this.page.locator('input[type=password]').filter({ visible: true }).first();
    try {
      await clave.waitFor({ state: 'visible', timeout: 3_000 });
    } catch (error) {
      if (error instanceof errors.TimeoutError) return;
      throw error;
    }
    if (!usuario || !password) throw new Error('QA_BLOQUEADO: faltan las credenciales de la aplicación.');
    const login = this.page.getByLabel(/usuario|correo|email|username/i)
      .or(this.page.locator('input:not([type=password]):not([type=hidden]):not([type=checkbox]):not([type=submit]):not([type=button])'))
      .filter({ visible: true }).first();
    await login.fill(usuario);
    await clave.fill(password);
    await this.boton('Ingresar|Iniciar sesión|Entrar|Login|Aceptar').click();
    try {
      await clave.waitFor({ state: 'hidden', timeout: 10_000 });
    } catch (error) {
      if (!(error instanceof errors.TimeoutError)) throw error;
      throw new Error('QA_BLOQUEADO: el formulario de inicio de sesión sigue visible.');
    }
  }
}
