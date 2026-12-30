import type { Reporter, TestCase, TestResult } from '@playwright/test/reporter';
import { appendFileSync, copyFileSync, existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { extname, join } from 'node:path';

function limpiar(texto: string): string {
  let seguro = texto.replace(/\x1b\[[0-9;]*m/g, '');
  for (const secreto of [process.env.APP_PASSWORD, process.env.DB_PASSWORD]) {
    if (secreto) seguro = seguro.split(secreto).join('[oculto]');
  }
  return seguro;
}

export default class ReporteQA implements Reporter {
  onTestEnd(test: TestCase, result: TestResult): void {
    const caso = test.tags.find(t => /^@CP\d+-\d+$/i.test(t))?.slice(1);
    const salida = process.env.QA_RESULTADOS;
    const carpeta = process.env.QA_EVIDENCIAS;
    if (!caso || !salida || !carpeta) return;
    const error = limpiar(result.error?.message || '');
    const faltaNavegador = /Executable doesn't exist|browserType\.launch:/.test(error);
    const bloqueo = faltaNavegador || /QA_BLOQUEADO:|net::ERR|ECONNREFUSED/i.test(error);
    const estado = result.status === 'passed' ? 'PASS' :
      result.status === 'skipped' || result.status === 'interrupted' || bloqueo ? 'BLOQUEADO' : 'FAIL';
    const dir = join(carpeta, caso);
    mkdirSync(dir, { recursive: true });
    const evidencias: string[] = [];
    const marca = process.env.QA_MARCA || String(Date.now());
    const adjuntos = new Map([['image/png', '.png'], ['video/webm', '.webm'], ['application/zip', '.zip']]);
    for (const [indice, adjunto] of result.attachments.entries()) {
      const extension = adjuntos.get(adjunto.contentType) ||
        (adjunto.name === 'trace' && adjunto.path && extname(adjunto.path) === '.zip' ? '.zip' : '');
      if (!extension) continue;
      const nombre = adjunto.name.replace(/[^\p{L}\p{N}_-]+/gu, '-').slice(0, 50) || 'evidencia';
      const destino = join(dir, caso + '_' + marca + '_' + (indice + 1) + '_' + nombre + extension);
      if (adjunto.body) writeFileSync(destino, adjunto.body);
      else if (adjunto.path && existsSync(adjunto.path)) copyFileSync(adjunto.path, destino);
      else continue;
      evidencias.push(destino);
    }
    const pasos = result.steps.filter(p => p.category === 'test.step').map(p => ({
      texto: p.title, ok: !p.error, ...(p.error && { error: limpiar(p.error.message || '') }),
    }));
    const causa = (faltaNavegador ? 'No se pudo abrir Chromium. Comprueba la instalación de Playwright en el runner.' :
      error.replace(/^.*?QA_BLOQUEADO:\s*/s, '').split('\n', 1)[0]) ||
      (estado === 'BLOQUEADO' ? 'Caso omitido o interrumpido en Playwright.' : '');
    appendFileSync(salida, JSON.stringify({
      caso, estado, titulo: test.title, pasos, causa, evidencias,
      inicio: result.startTime.toISOString(),
      fin: new Date(result.startTime.getTime() + result.duration).toISOString(),
      duracion_s: result.duration / 1000,
      modo: process.env.BASE_URL ? 'Ambiente real' : 'DEMO (mock)',
    }) + '\n', 'utf8');
  }
}
