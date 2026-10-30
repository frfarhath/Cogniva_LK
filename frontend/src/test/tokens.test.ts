//frontend/src/test/tokens.test.ts
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

const SRC = join(process.cwd(), 'src');
const COLOR = /#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|\boklch\(/;

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    return statSync(full).isDirectory() ? walk(full) : [full];
  });
}

describe('theme tokens', () => {
  it('keeps literal colors in styles/theme.css only', () => {
    const offenders = walk(SRC)
      .filter((f) => /\.(css|tsx?)$/.test(f))
      .filter((f) => !f.endsWith('theme.css') && !/\.test\.tsx?$/.test(f))
      .filter((f) => COLOR.test(readFileSync(f, 'utf8')));
    expect(offenders).toEqual([]);
  });

  it('defines every color token in both themes', () => {
    const css = readFileSync(join(SRC, 'styles/theme.css'), 'utf8');
    const block = (selector: string) => css.split(selector)[1]!.split('}')[0]!;
    const names = (text: string) => [...text.matchAll(/(--color-[\w-]+|--shadow-(?:light|dark)):/g)].map((m) => m[1]).sort();
    expect(names(block("[data-theme='dark'] {"))).toEqual(names(block(":root,\n[data-theme='light'] {")));
  });
});
