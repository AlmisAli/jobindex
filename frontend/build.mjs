import { readFile, writeFile, mkdir, copyFile } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import { build } from 'esbuild';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const root = fileURLToPath(new URL('../', import.meta.url));
const output = path.join(root, 'catalog/static/catalog');
const modules = path.join(root, 'node_modules');
await mkdir(output, { recursive: true });
const css = spawnSync(process.execPath, [
  path.join(modules, '@tailwindcss/cli/dist/index.mjs'),
  '-i', 'frontend/input.css', '-o', 'catalog/static/catalog/utilities.css', '--minify',
], { cwd: root, stdio: 'inherit' });
if (css.error) throw css.error;
if (css.status !== 0) process.exit(css.status || 1);
await build({
  absWorkingDir: root, entryPoints: ['frontend/components.js'],
  outfile: path.join(output, 'components.js'), bundle: true, minify: true,
  platform: 'browser', target: ['es2020'], legalComments: 'inline',
});
await copyFile(path.join(modules, 'htmx.org/dist/htmx.min.js'), path.join(output, 'htmx.min.js'));

// Existing Django icon include names remain stable; aliases resolve only here.
const icons = {
  search: 'search', 'map-pin': 'map-pin', filter: 'list-filter', x: 'x',
  'chevron-down': 'chevron-down', 'chevron-left': 'chevron-left', 'chevron-right': 'chevron-right',
  'arrow-up-right': 'arrow-up-right', bookmark: 'bookmark', check: 'check', moon: 'moon', sun: 'sun',
  monitor: 'monitor', menu: 'menu', user: 'user', 'log-out': 'log-out', briefcase: 'briefcase-business',
  bell: 'bell', settings: 'settings', 'arrow-left': 'arrow-left', 'arrow-right': 'arrow-right',
  info: 'info', 'alert-circle': 'circle-alert', loader: 'loader-circle', trash: 'trash-2', lock: 'lock',
  eye: 'eye', 'eye-off': 'eye-off', plus: 'plus', sliders: 'sliders-horizontal', refresh: 'refresh-cw',
};
const symbols = [];
for (const [id, name] of Object.entries(icons)) {
  const svg = await readFile(path.join(modules, 'lucide-static/icons', `${name}.svg`), 'utf8');
  const body = svg.match(/<svg\b[^>]*>([\s\S]*?)<\/svg>/)?.[1];
  if (!body) throw new Error(`Invalid Lucide icon: ${name}`);
  symbols.push(`<symbol id="${id}" viewBox="0 0 24 24">${body.trim()}</symbol>`);
}
await writeFile(path.join(output, 'icons.svg'), `<!-- Lucide static icons; license in THIRD_PARTY_LICENSES.txt -->\n<svg xmlns="http://www.w3.org/2000/svg" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">\n${symbols.join('\n')}\n</svg>\n`);
const licenses = [
  ['Tailwind CSS', 'tailwindcss/LICENSE'],
  ['Flowbite', 'flowbite/LICENSE.md'],
  ['HTMX', 'htmx.org/LICENSE'],
  ['Lucide (including Feather-derived icons)', 'lucide-static/LICENSE'],
];
const notices = ['Self-hosted frontend dependencies. Package versions are pinned in package-lock.json.'];
for (const [name, file] of licenses) notices.push(`${name}\n${await readFile(path.join(modules, file), 'utf8')}`);
await writeFile(path.join(output, 'THIRD_PARTY_LICENSES.txt'), notices.join('\n\n--------------------\n\n'));
