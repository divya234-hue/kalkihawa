// Fails the build if anything from the design previews (sample numbers) ended up in the production build.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

const banned = ['KALKIHAWA_DESIGN_PREVIEW_ONLY', 'Design preview', 'sample-forecasts', 'design-preview'];
const files = [];
const walk = (dir) => readdirSync(dir).forEach((f) => (statSync(join(dir, f)).isDirectory() ? walk(join(dir, f)) : files.push(join(dir, f))));
walk('dist');
const bad = files.filter((f) => /\.(html|js|css|json)$/.test(f) && banned.some((b) => readFileSync(f, 'utf8').includes(b)));
if (bad.length) {
  console.error('Design preview content found in the production build:', bad);
  process.exit(1);
}
console.log(`check-dist: ${files.length} files in dist/, no design-preview content.`);
