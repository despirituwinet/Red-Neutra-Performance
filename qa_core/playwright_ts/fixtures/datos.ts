import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const ejecutar = promisify(execFile);

export type Dato = { campos: Record<string, string | number | string[]>; identificador: string; consulta?: string };
export type Consulta = { total: number; esperado: string; cumple: boolean };

export async function leerDatos<T>(tipo: 'dato' | 'registro' | 'consulta', nombre: string): Promise<T> {
  if (!/^[\p{L}\p{N}_.-]{1,80}$/u.test(nombre) || nombre === '.' || nombre === '..') {
    throw new Error('QA_BLOQUEADO: el nombre del dato o consulta no es válido.');
  }
  try {
    const { stdout } = await ejecutar(process.env.QA_PYTHON || 'python',
      ['-B', '-m', 'qa_core.datos_playwright', tipo, nombre],
      { windowsHide: true, timeout: 60_000, maxBuffer: 512 * 1024, encoding: 'utf8' });
    return JSON.parse(stdout) as T;
  } catch (error) {
    const detalle = (error as { stderr?: string }).stderr?.trim();
    throw new Error(detalle?.startsWith('QA_BLOQUEADO:') ? detalle : 'QA_BLOQUEADO: no se pudo consultar el dato de prueba.');
  }
}
