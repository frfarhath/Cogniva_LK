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
