//frontend/src/lib/lib.test.ts
import { describe, expect, it } from 'vitest';
import { formatBytes } from './format';
import { hasActiveDocuments, isTerminal, statusInfo } from './documentStatus';
import { validateFiles } from './uploadValidation';
import { fieldErrorsFrom } from './formErrors';
import { ApiError } from '../api/errors';
import type { DocumentSummary } from '../api/types';

const pdf = (name: string, size = 1000) => new File([new Uint8Array(size)], name, { type: 'application/pdf' });

describe('format and status', () => {
  it('formats bytes', () => {
    expect(formatBytes(512)).toBe('512 B');
    expect(formatBytes(1536)).toBe('1.5 KB');
    expect(formatBytes(5 * 1024 * 1024)).toBe('5.0 MB');
  });
  it('classifies statuses', () => {
    expect(isTerminal('ready') && isTerminal('failed') && isTerminal('partially_failed')).toBe(true);
    expect(isTerminal('embedding')).toBe(false);
    expect(statusInfo('failed').kind).toBe('error');
    expect(statusInfo('chunking').label).toBe('Processing: Splitting text');
  });
  it('detects active documents', () => {
    const doc = (status: DocumentSummary['status']) => ({ status }) as DocumentSummary;
    const page = (items: DocumentSummary[]) => ({ items, total: items.length, limit: 20, offset: 0 });
    expect(hasActiveDocuments(page([doc('ready'), doc('pending')]))).toBe(true);
    expect(hasActiveDocuments(page([doc('ready'), doc('failed')]))).toBe(false);
  });
});

describe('validateFiles', () => {
  it('refuses non-PDF, empty, oversized, duplicate and surplus files', () => {
    const big = pdf('big.pdf', 26 * 1024 * 1024);
    const { accepted, problems } = validateFiles([pdf('a.pdf'), pdf('a.pdf'), pdf('notes.txt'), pdf('empty.pdf', 0), big]);
    expect(accepted.map((f) => f.name)).toEqual(['a.pdf']);
    expect(problems).toHaveLength(4);
    const many = Array.from({ length: 12 }, (_, i) => pdf(`f${i}.pdf`));
    const res = validateFiles(many);
    expect(res.accepted).toHaveLength(10);
    expect(res.problems).toHaveLength(2);
  });
  it('accepts uppercase extensions', () => {
    expect(validateFiles([pdf('A.PDF')]).accepted).toHaveLength(1);
  });
});

describe('fieldErrorsFrom', () => {
  it('maps name conflicts and 422 details to fields, others to a form message', () => {
    expect(fieldErrorsFrom(new ApiError({ status: 409, code: 'collection_name_taken', message: 'x' })).name).toMatch(/already have/);
    const detail = { status: 422, code: 'validation_error', message: 'x', details: [{ loc: ['body', 'name'], msg: 'too short', type: 't' }] };
    expect(fieldErrorsFrom(new ApiError(detail))).toEqual({ name: 'too short' });
    expect(fieldErrorsFrom(new ApiError({ status: 500, code: 'internal_error', message: 'secret' })).form).not.toMatch(/secret/);
  });
});