//frontend/src/api/errors.ts
/** Mirrors the backend envelope: {"error": {"code", "message", "request_id", "details"?}} */
export interface ErrorDetail {
  loc: string[];
  msg: string | null;
  type: string | null;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | undefined;
  readonly details: ErrorDetail[] | undefined;
  /** Parsed JSON body when present (the readiness probe returns its own shape on 503). */
  readonly body: unknown;

  constructor(init: {
    status: number;
    code: string;
    message: string;
    requestId?: string;
    details?: ErrorDetail[];
    body?: unknown;
  }) {
    super(init.message);
    this.name = 'ApiError';
    this.status = init.status;
    this.code = init.code;
    this.requestId = init.requestId;
    this.details = init.details;
    this.body = init.body;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function errorFromResponse(status: number, text: string): ApiError {
  let body: unknown;
  try {
    body = text ? JSON.parse(text) : undefined;
  } catch {
    body = undefined;
  }
  const envelope = isRecord(body) && isRecord(body.error) ? body.error : undefined;
  if (envelope && typeof envelope.code === 'string') {
    return new ApiError({
      status,
      code: envelope.code,
      message: typeof envelope.message === 'string' ? envelope.message : 'Request failed.',
      requestId: typeof envelope.request_id === 'string' ? envelope.request_id : undefined,
      details: Array.isArray(envelope.details) ? (envelope.details as ErrorDetail[]) : undefined,
      body,
    });
  }
  return new ApiError({ status, code: `http_${status}`, message: 'Request failed.', body });
}

const MESSAGES: Record<string, string> = {
  authentication_required: 'Please sign in to continue.',
  token_expired: 'Your session expired. Please try again.',
  invalid_token: 'Your session is not valid. Please sign in again.',
  auth_not_configured: 'Sign-in is not configured on the server yet.',
  auth_unavailable: 'Sign-in could not be verified right now. Try again shortly.',
  rate_limited: 'Too many requests. Wait a moment and try again.',
  llm_rate_limited: 'The AI service is busy. Wait a moment and try again.',
  llm_timeout: 'The AI service took too long to respond. Try again.',
  llm_unavailable: 'The AI service is unavailable right now. Try again shortly.',
  llm_not_configured: 'AI answers are not configured on the server.',
  retrieval_not_configured: 'Search is not configured on the server.',
  embedding_unavailable: 'The search model is not available right now.',
  index_unavailable: 'The search index needs to be rebuilt. Use Reindex.',
  index_model_mismatch: 'The search index was built with a different model. Use Reindex.',
  length_required: 'The upload could not be sent. Try again.',
  payload_too_large: 'The upload is too large.',
  network_error: 'Could not reach the server. Check your connection and that the API is running.',
  timeout: 'The request took too long. Try again.',
};

/** A message that is safe to show. Server internals (5xx) are never echoed. */
export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    const known = MESSAGES[error.code];
    if (known) return known;
    if (error.status >= 500) return 'Something went wrong on the server. Try again shortly.';
    if (error.code !== `http_${error.status}` && error.message) return error.message;
    return 'The request could not be completed.';
  }
  return 'Something went wrong. Try again.';
}
