//frontend/src/api/client.test.ts
import { describe, expect, it, vi } from 'vitest';
import { createApiClient } from './client';
import { ApiError, describeError } from './errors';

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

const envelope = (code: string, message = 'msg') => ({ error: { code, message, request_id: 'req-12345678' } });

function setup(responses: Response[], getToken = vi.fn().mockResolvedValue('tok')) {
  const fetchImpl = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(async () => responses.shift() ?? json({}));
  const api = createApiClient({ baseUrl: 'http://api.test', getToken, fetchImpl: fetchImpl as unknown as typeof fetch });
  return { api, fetchImpl, getToken };
}

describe('api client', () => {
  it('sends a bearer token and parses JSON', async () => {
    const { api, fetchImpl } = setup([json({ ok: 1 })]);
    await expect(api.get('/api/v1/me')).resolves.toEqual({ ok: 1 });
    const [url, init] = fetchImpl.mock.calls[0]!;
    expect(url).toBe('http://api.test/api/v1/me');
    expect((init!.headers as Record<string, string>).Authorization).toBe('Bearer tok');
  });

  it('skips auth for public endpoints', async () => {
    const { api, getToken } = setup([json({ status: 'ready', checks: {} })]);
    await api.get('/health/ready', { auth: false });
    expect(getToken).not.toHaveBeenCalled();
  });

  it('builds query strings and drops undefined values', async () => {
    const { api, fetchImpl } = setup([json({})]);
    await api.get('/x', { query: { limit: 5, status: undefined, q: 'a b' } });
    expect(fetchImpl.mock.calls[0]![0]).toBe('http://api.test/x?limit=5&q=a+b');
  });

  it('parses the backend error envelope', async () => {
    const { api } = setup([json(envelope('collection_name_taken', 'taken'), 409)]);
    const error = await api.post('/x', { json: {} }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 409, code: 'collection_name_taken', requestId: 'req-12345678' });
  });

  it('returns undefined for 204', async () => {
    const { api } = setup([new Response(null, { status: 204 })]);
    await expect(api.delete('/x')).resolves.toBeUndefined();
  });

  it('does not set Content-Type for multipart bodies', async () => {
    const { api, fetchImpl } = setup([json({})]);
    await api.post('/upload', { form: new FormData() });
    const init = fetchImpl.mock.calls[0]![1];
    expect((init!.headers as Record<string, string>)['Content-Type']).toBeUndefined();
  });

  it('retries once with a fresh token on token_expired', async () => {
    const { api, getToken } = setup([json(envelope('token_expired'), 401), json({ ok: true })]);
    await expect(api.get('/x')).resolves.toEqual({ ok: true });
    expect(getToken).toHaveBeenNthCalledWith(2, { skipCache: true });
  });

  it('does not retry other errors, including 5xx', async () => {
    const { api, fetchImpl } = setup([json(envelope('internal_error'), 500), json({})]);
    await expect(api.post('/x')).rejects.toMatchObject({ status: 500 });
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  it('maps network failures and timeouts', async () => {
    const failing = createApiClient({
      baseUrl: 'http://api.test',
      getToken: async () => 't',
      fetchImpl: (async () => { throw new TypeError('fail'); }) as unknown as typeof fetch,
    });
    await expect(failing.get('/x')).rejects.toMatchObject({ code: 'network_error' });

    const hanging = createApiClient({
      baseUrl: 'http://api.test',
      getToken: async () => 't',
      fetchImpl: ((_u: string, init: RequestInit) =>
        new Promise((_res, rej) => init.signal!.addEventListener('abort', () => rej(new DOMException('a', 'AbortError'))))) as unknown as typeof fetch,
    });
    await expect(hanging.get('/x', { timeoutMs: 20 })).rejects.toMatchObject({ code: 'timeout' });
  });

  it('fails with authentication_required when no token is available', async () => {
    const { api, fetchImpl } = setup([], vi.fn().mockResolvedValue(null));
    await expect(api.get('/x')).rejects.toMatchObject({ code: 'authentication_required' });
    expect(fetchImpl).not.toHaveBeenCalled();
  });
});

describe('describeError', () => {
  it('uses friendly text for known codes and hides 5xx details', () => {
    expect(describeError(new ApiError({ status: 429, code: 'rate_limited', message: 'x' }))).toMatch(/Too many/);
    expect(describeError(new ApiError({ status: 500, code: 'internal_error', message: 'stack trace' }))).not.toMatch(/stack/);
    expect(describeError(new Error('boom'))).toBe('Something went wrong. Try again.');
  });
});
