// frontend/src/api/endpoints.ts
import type { ApiClient } from './client';
import { ApiError } from './errors';
import type { MeResponse, ReadyResponse } from './types';

export const API_PREFIX = '/api/v1';

export const getMe = (api: ApiClient, signal?: AbortSignal) =>
  api.get<MeResponse>(`${API_PREFIX}/me`, { signal });

/**
 * /health/ready answers 503 with its own body ({status, checks}), not the error envelope,
 * so a 503 is turned back into a normal result here.
 */
export async function getReadiness(api: ApiClient, signal?: AbortSignal): Promise<ReadyResponse> {
  try {
    return await api.get<ReadyResponse>('/health/ready', { auth: false, signal });
  } catch (error) {
    if (error instanceof ApiError && error.status === 503) {
      const body = error.body as Partial<ReadyResponse> | undefined;
      if (body && body.status === 'not_ready' && body.checks) return body as ReadyResponse;
    }
    throw error;
  }
}
