// frontend/src/api/endpoints.ts
import type { ApiClient } from './client';
import { ApiError } from './errors';
import type {
  Collection,
  DocumentStatusResponse,
  DocumentSummary,
  MeResponse,
  Page,
  ReadyResponse,
  UploadResponse,
} from './types';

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


const id = encodeURIComponent;
export interface PageParams {
  limit: number;
  offset: number;
}

// ---- Collections ----
export const listCollections = (api: ApiClient, { limit, offset }: PageParams, signal?: AbortSignal) =>
  api.get<Page<Collection>>(`${API_PREFIX}/collections`, { query: { limit, offset }, signal });

export const getCollection = (api: ApiClient, collectionId: string, signal?: AbortSignal) =>
  api.get<Collection>(`${API_PREFIX}/collections/${id(collectionId)}`, { signal });

/** An empty description is omitted on create. */
export const createCollection = (api: ApiClient, input: { name: string; description: string }) =>
  api.post<Collection>(`${API_PREFIX}/collections`, {
    json: { name: input.name, ...(input.description ? { description: input.description } : {}) },
  });

/** The backend stores an empty description as null, so sending '' clears it. */
export const updateCollection = (
  api: ApiClient,
  collectionId: string,
  input: { name: string; description: string },
) => api.patch<Collection>(`${API_PREFIX}/collections/${id(collectionId)}`, { json: input });

export const deleteCollection = (api: ApiClient, collectionId: string) =>
  api.delete<void>(`${API_PREFIX}/collections/${id(collectionId)}`);

// ---- Documents ----
export const listDocuments = (
  api: ApiClient,
  collectionId: string,
  { limit, offset }: PageParams,
  signal?: AbortSignal,
) =>
  api.get<Page<DocumentSummary>>(`${API_PREFIX}/collections/${id(collectionId)}/documents`, {
    query: { limit, offset },
    signal,
  });

/** Multipart field name is "files" (repeated). Never retried automatically: it can create duplicates. */
export const uploadDocuments = (api: ApiClient, collectionId: string, files: File[]) => {
  const form = new FormData();
  for (const file of files) form.append('files', file, file.name);
  return api.post<UploadResponse>(`${API_PREFIX}/collections/${id(collectionId)}/documents`, {
    form,
    timeoutMs: 5 * 60_000,
  });
};

export const reprocessDocument = (api: ApiClient, documentId: string) =>
  api.post<DocumentStatusResponse>(`${API_PREFIX}/documents/${id(documentId)}/reprocess`);

export const deleteDocument = (api: ApiClient, documentId: string) =>
  api.delete<void>(`${API_PREFIX}/documents/${id(documentId)}`);
