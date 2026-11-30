//frontend/src/config/limits.ts
/**
 * Client-side mirrors of backend defaults (MAX_UPLOAD_SIZE_MB, MAX_FILES_PER_UPLOAD).
 * They only give faster feedback; the server stays the authority and its rejections are shown.
 */
export const MAX_UPLOAD_MB = 25;
export const MAX_FILES_PER_UPLOAD = 10;
export const COLLECTION_PAGE_SIZE = 12;
export const DOCUMENT_PAGE_SIZE = 20;
/** Page size when a whole list is needed at once. The backend allows at most 100 per request. */
export const FETCH_ALL_PAGE_SIZE = 100;
export const POLL_MS = 3000;
export const NAME_MAX = 200;
export const DESCRIPTION_MAX = 2000;
/** Sign the user out after this long without activity; a warning shows first. */
export const IDLE_TIMEOUT_MS = 30 * 60_000;
export const IDLE_WARNING_MS = 60_000;