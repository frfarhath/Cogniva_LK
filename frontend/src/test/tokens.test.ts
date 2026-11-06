
// frontend/src/test/tokens.test.ts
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

function extractThemeBlock(css: string, selector: RegExp): string {
  const match = selector.exec(css);

  if (!match || match.index === undefined) {
    throw new Error(`Theme selector not found: ${selector}`);
  }

  const openingBrace = css.indexOf('{', match.index);
  const closingBrace = css.indexOf('}', openingBrace);

  if (openingBrace === -1 || closingBrace === -1) {
    throw new Error(`Invalid CSS block for selector: ${selector}`);
  }

  return css.slice(openingBrace + 1, closingBrace);
}

function tokenNames(block: string): string[] {
  return [
    ...block.matchAll(/(--color-[\w-]+|--shadow-(?:light|dark)):/g),
  ]
    .map((match) => match[1]!)
    .sort();
}

describe('theme tokens', () => {
  it('keeps literal colors in styles/theme.css only', () => {
    const offenders = walk(SRC)
      .filter((file) => /\.(css|tsx?)$/.test(file))
      .filter(
        (file) =>
          !file.endsWith('theme.css') && !/\.test\.tsx?$/.test(file),
      )
      .filter((file) => COLOR.test(readFileSync(file, 'utf8')));

    expect(offenders).toEqual([]);
  });

  it('defines every color token in both themes', () => {
    const css = readFileSync(join(SRC, 'styles/theme.css'), 'utf8');

    const lightTheme = extractThemeBlock(
      css,
      /:root,\s*\[data-theme='light'\]\s*/,
    );

    const darkTheme = extractThemeBlock(
      css,
      /\[data-theme='dark'\]\s*/,
    );

    expect(tokenNames(darkTheme)).toEqual(tokenNames(lightTheme));
  });
});
