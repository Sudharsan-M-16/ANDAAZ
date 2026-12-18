// Private static capture. Always close the loopback viewer and Chromium.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { chromium } from '../frontend/node_modules/playwright/index.mjs';

export const host = 'http://127.0.0.1:5174';
export async function browse(task, root = process.cwd()) {
  const server = spawn(process.execPath, ['play.mjs'], { cwd: root, stdio: ['ignore', 'pipe', 'inherit'] });
  try {
    const result = await Promise.race([
      once(server.stdout, 'data'),
      once(server, 'exit').then(() => { throw new Error('Loopback viewer unavailable'); })
    ]);
    if (!String(result[0]).includes(host)) throw new Error('Unexpected viewer address');
    const browser = await chromium.launch();
    try {
      await task(browser);
    } finally { await browser.close(); }
  } finally { server.kill(); }
}
