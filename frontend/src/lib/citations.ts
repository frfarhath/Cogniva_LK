export type Segment = { type: 'text'; value: string } | { type: 'cite'; ids: string[]; raw: string };

const MARKER = /\[\s*S\d+(?:\s*,\s*S\d+)*\s*\]/g;

/** Splits answer text into plain text and citation markers such as [S1], [S1][S2] or [S1, S2]. */
export function parseCitations(text: string): Segment[] {
  const segments: Segment[] = [];
  let last = 0;
  for (const match of text.matchAll(MARKER)) {
    const index = match.index ?? 0;
    if (index > last) segments.push({ type: 'text', value: text.slice(last, index) });
    segments.push({ type: 'cite', ids: [...match[0].matchAll(/S\d+/g)].map((m) => m[0]), raw: match[0] });
    last = index + match[0].length;
  }
  if (last < text.length) segments.push({ type: 'text', value: text.slice(last) });
  return segments;
}
