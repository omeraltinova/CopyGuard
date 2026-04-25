import { cp, rm } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const currentDir = dirname(fileURLToPath(import.meta.url));
const frontendDir = resolve(currentDir, '..');
const projectRoot = resolve(frontendDir, '..');
const sourceDir = resolve(frontendDir, 'out');
const targetDir = resolve(projectRoot, 'backend', 'static');

await rm(targetDir, { recursive: true, force: true });
await cp(sourceDir, targetDir, { recursive: true });
