import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

const SRC = join(__dirname, '..');
const LITERAL = /#[0-9a-fA-F]{3,8}\b|\brgba?\(\s*\d|\bhsla?\(\s*\d/;

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return /\.(css|ts|tsx)$/.test(name) ? [path] : [];
  });
}

describe('design tokens', () => {
  it('keeps literal colors in styles/theme.css only', () => {
    const offenders = files(SRC)
      .filter((f) => !f.endsWith(join('styles', 'theme.css')) && !f.endsWith('tokens.test.ts'))
      .filter((f) => LITERAL.test(readFileSync(f, 'utf8')));
    expect(offenders).toEqual([]);
  });
});
