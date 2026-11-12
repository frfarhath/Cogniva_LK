import { vi } from 'vitest';

/** A stand-in for the API client: every method is a vi.fn() the test can program. */
export function makeFakeApi() {
  return {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  };
}
