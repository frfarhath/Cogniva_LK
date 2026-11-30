// frontend/src/api/client.ts
import { ApiError, errorFromResponse } from './errors';

export type TokenProvider = (options?: { skipCache?: boolean }) => Promise<string | null>;
type QueryValue = string | number | boolean | null | undefined;

export interface RequestOptions {
  query?: Record<string, QueryValue>;
  json?: unknown;
  /** Multipart upload. Never set Content-Type yourself: the browser adds the boundary. */
  form?: FormData;
  signal?: AbortSignal;
  timeoutMs?: number;
  /** Set false for public endpoints such as /health/*. */
  auth?: boolean;
}

export interface ApiClient {
  get<T>(path: string, options?: RequestOptions): Promise<T>;
  post<T>(path: string, options?: RequestOptions): Promise<T>;
  put<T>(path: string, options?: RequestOptions): Promise<T>;
  patch<T>(path: string, options?: RequestOptions): Promise<T>;
  delete<T>(path: string, options?: RequestOptions): Promise<T>;
}

export interface ApiClientConfig {
  baseUrl: string;
  getToken?: TokenProvider;
  defaultTimeoutMs?: number;
  fetchImpl?: typeof fetch;
}

/** Normal reads should answer in well under this. Slow calls (AI, uploads) set their own timeout. */
const DEFAULT_TIMEOUT_MS = 20_000;

function buildUrl(
  baseUrl: string,
  path: string,
  query?: RequestOptions['query'],
): string {
  const url = new URL(baseUrl + (path.startsWith('/') ? path : `/${path}`));

  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null) {
      url.searchParams.set(key, String(value));
    }
  }

  return url.toString();
}

export function createApiClient(config: ApiClientConfig): ApiClient {
  const doFetch = config.fetchImpl ?? ((input, init) => fetch(input, init));
  const defaultTimeout = config.defaultTimeoutMs ?? DEFAULT_TIMEOUT_MS;

  async function attempt<T>(
    method: string,
    path: string,
    options: RequestOptions,
    freshToken: boolean,
  ): Promise<T> {
    const headers: Record<string, string> = {
      Accept: 'application/json',
    };

    if (options.auth !== false) {
      const token = config.getToken
        ? await config.getToken(freshToken ? { skipCache: true } : undefined)
        : null;

      if (!token) {
        throw new ApiError({
          status: 401,
          code: 'authentication_required',
          message: 'Authentication required.',
        });
      }

      headers.Authorization = `Bearer ${token}`;
    }

    let body: BodyInit | undefined;

    if (options.form) {
      body = options.form;
    } else if (options.json !== undefined) {
      headers['Content-Type'] = 'application/json';
      body = JSON.stringify(options.json);
    }

    const controller = new AbortController();
    let timedOut = false;

    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, options.timeoutMs ?? defaultTimeout);

    const onCallerAbort = () => controller.abort();

    options.signal?.addEventListener('abort', onCallerAbort);

    if (options.signal?.aborted) {
      controller.abort();
    }

    try {
      const response = await doFetch(
        buildUrl(config.baseUrl, path, options.query),
        {
          method,
          headers,
          body,
          signal: controller.signal,
        },
      );

      const text = await response.text();

      if (!response.ok) {
        throw errorFromResponse(response.status, text);
      }

      if (response.status === 204 || text === '') {
        return undefined as T;
      }

      return JSON.parse(text) as T;
    } catch (error) {
      if (error instanceof ApiError) {
        throw error;
      }

      if (timedOut) {
        throw new ApiError({
          status: 0,
          code: 'timeout',
          message: 'The request timed out.',
        });
      }

      if (options.signal?.aborted) {
        throw error;
      }

      throw new ApiError({
        status: 0,
        code: 'network_error',
        message: 'Network error.',
      });
    } finally {
      clearTimeout(timer);
      options.signal?.removeEventListener('abort', onCallerAbort);
    }
  }

  async function request<T>(
    method: string,
    path: string,
    options: RequestOptions = {},
  ): Promise<T> {
    try {
      return await attempt<T>(method, path, options, false);
    } catch (error) {
      // The backend rejects expired tokens before executing the handler.
      // A single retry with a fresh token therefore cannot duplicate a write.
      if (
        error instanceof ApiError &&
        error.code === 'token_expired' &&
        options.auth !== false
      ) {
        return attempt<T>(method, path, options, true);
      }

      // A dropped connection on a read is safe to repeat once. A TIMEOUT is not retried: the
      // server is already busy, and a second identical request only doubles the load and the
      // wait before the user sees an error. Writes are never retried.
      if (
        method === 'GET' &&
        error instanceof ApiError &&
        error.code === 'network_error' &&
        !options.signal?.aborted
      ) {
        return attempt<T>(method, path, options, false);
      }

      throw error;
    }
  }

  return {
    get: (path, options) => request('GET', path, options),
    post: (path, options) => request('POST', path, options),
    put: (path, options) => request('PUT', path, options),
    patch: (path, options) => request('PATCH', path, options),
    delete: (path, options) => request('DELETE', path, options),
  };
}