import { describe, expect, it } from 'vitest';
import { parseCitations } from './citations';

describe('parseCitations', () => {
  it('splits text and markers, including [S1][S2] and [S1, S2]', () => {
    expect(parseCitations('ATP stores energy [S1][S2]. More [S3, S4].')).toEqual([
      { type: 'text', value: 'ATP stores energy ' },
      { type: 'cite', ids: ['S1'], raw: '[S1]' },
      { type: 'cite', ids: ['S2'], raw: '[S2]' },
      { type: 'text', value: '. More ' },
      { type: 'cite', ids: ['S3', 'S4'], raw: '[S3, S4]' },
      { type: 'text', value: '.' },
    ]);
  });
  it('leaves ordinary brackets alone and never produces HTML', () => {
    const out = parseCitations('see [1] and <b>x</b>');
    expect(out).toEqual([{ type: 'text', value: 'see [1] and <b>x</b>' }]);
  });
});
