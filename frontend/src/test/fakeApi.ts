//frontend/src/test/fakeApi.ts

import { vi } from 'vitest';
import type { ApiClient } from '../api/client';

export const makeFakeApi = () => ({
  get: vi.fn(),
  post: vi.fn(),
  put: vi.fn(),
  patch: vi.fn(),
  delete: vi.fn(),
}) satisfies Record<keyof ApiClient, unknown>;