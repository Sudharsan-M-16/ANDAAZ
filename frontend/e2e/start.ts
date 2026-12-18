import { createServer } from 'vite';
import type { FullConfig } from '@playwright/test';

// Bind directly. A preflight connect to an unbound loopback port can hang in WSL.
export default async function start(config: FullConfig) {
  const url = new URL(config.projects[0].use.baseURL ?? '');
  if (url.hostname !== '127.0.0.1') throw Error('The test viewer must be local');
  const server = await createServer({ server: { host: url.hostname, port: Number(url.port), strictPort: true } });
  await server.listen();
  return () => server.close();
}
