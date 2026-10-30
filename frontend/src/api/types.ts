// frontend/src/api/types.ts
/** Types copied from backend/app/schemas. Only add a type when its endpoint is wired up. */
export interface MeResponse {
  id: string;
  clerk_user_id: string;
  created_at: string;
}

export interface ReadyResponse {
  status: 'ready' | 'not_ready';
  checks: Record<string, 'ok' | 'failed'>;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}


export interface Collection {
  id: string;
  name: string;
  description: string | null;
  document_count: number;
  created_at: string;
  updated_at: string;
}

export type DocumentStatus =
  | 'pending'
  | 'validating'
  | 'extracting'
  | 'chunking'
  | 'embedding'
  | 'indexing'
  | 'extracting_topics'
  | 'ready'
  | 'partially_failed'
  | 'failed';

export interface DocumentError {
  stage: string | null;
  code: string;
  message: string | null;
}

export interface DocumentSummary {
  id: string;
  collection_id: string;
  original_filename: string;
  size_bytes: number;
  page_count: number | null;
  status: DocumentStatus;
  error: DocumentError | null;
  created_at: string;
  processed_at: string | null;
}

export interface UploadResult {
  filename: string;
  outcome: 'accepted' | 'duplicate' | 'rejected';
  document_id: string | null;
  error_code: string | null;
  message: string | null;
}

export interface UploadResponse {
  accepted: number;
  duplicates: number;
  rejected: number;
  results: UploadResult[];
}

export interface DocumentStatusResponse {
  id: string;
  status: DocumentStatus;
  is_terminal: boolean;
  error: DocumentError | null;
  page_count: number | null;
  chunk_count: number;
  processing_attempts: number;
  processed_at: string | null;
  updated_at: string;
}