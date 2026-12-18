import { expect, test } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { App } from './App';
test('exposes honest readiness without generation controls', () => {
  const html = renderToStaticMarkup(<App />);
  expect(html).toContain('ANDAAZ');
  expect(html).toContain('not configured');
  expect(html).not.toContain('<button');
});
