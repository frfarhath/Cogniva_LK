// frontend/src/api/endpoints.test.ts
import { describe, expect, it } from 'vitest';
import { createApiClient } from './client';
import { getReadiness } from './endpoints';

describe('getReadiness', () => {
  it('turns the 503 not_ready body back into a result', async () => {
    const body = { status: 'not_ready', checks: { database: 'failed', storage: 'ok' } };
    const api = createApiClient({
      baseUrl: 'http://api.test',
      fetchImpl: (async () => new Response(JSON.stringify(body), { status: 503 })) as unknown as typeof fetch,
    });
    await expect(getReadiness(api)).resolves.toEqual(body);
  });
});


describe('uploadDocuments and collection calls', () => {
  it('sends repeated "files" parts as multipart without a manual Content-Type', async () => {
    const calls: [string, RequestInit][] = [];
    const api = createApiClient({
      baseUrl: 'http://api.test',
      getToken: async () => 't',
      fetchImpl: (async (url: string, init: RequestInit) => {
        calls.push([url, init]);
        return new Response(JSON.stringify({ accepted: 2, duplicates: 0, rejected: 0, results: [] }), { status: 202 });
      }) as unknown as typeof fetch,
    });
    const { uploadDocuments, updateCollection, createCollection } = await import('./endpoints');
    const a = new File(['%PDF-1'], 'a.pdf', { type: 'application/pdf' });
    const b = new File(['%PDF-2'], 'b.pdf', { type: 'application/pdf' });
    await uploadDocuments(api, 'cid', [a, b]);
    const [url, init] = calls[0]!;
    expect(url).toBe('http://api.test/api/v1/collections/cid/documents');
    expect((init.headers as Record<string, string>)['Content-Type']).toBeUndefined();
    expect((init.body as FormData).getAll('files')).toHaveLength(2);

    await createCollection(api, { name: 'Bio', description: '' });
    expect(JSON.parse(calls[1]![1].body as string)).toEqual({ name: 'Bio' });
    await updateCollection(api, 'cid', { name: 'Bio', description: '' });
    expect(calls[2]![1].method).toBe('PATCH');
    expect(JSON.parse(calls[2]![1].body as string)).toEqual({ name: 'Bio', description: '' });
  });
});