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

// ---- Collections ----

export interface Collection {
  id: string;
  name: string;
  description: string | null;
  document_count: number;
  created_at: string;
  updated_at: string;
}

// ---- Documents ----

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

export interface DocumentDetail extends DocumentSummary {
  sha256: string;
  chunk_count: number;
  processing_attempts: number;
  updated_at: string;
}


// ---- Document Statistics and Quiz Progress ----

export interface TopicProgress {
  topic_id: string | null;
  topic_name: string | null;
  attempts: number;
  correct: number;
  accuracy: number;
}

export interface ProgressResponse {
  attempts: number;
  correct: number;
  accuracy: number;
  questions_attempted: number;
  questions_total: number;
  topics: TopicProgress[];
}

export interface DocumentStats {
  document_id: string;
  filename: string;
  status: DocumentStatus;
  page_count: number | null;
  chunk_count: number;
  messages: number;
  questions_total: number;
  mcq_questions: number;
  short_answer_questions: number;
  attempts: number;
  correct: number;
  accuracy: number;
  questions_attempted: number;
}

// ---- Topics ----

export interface DocumentTopic {
  topic_id: string;
  topic_name: string;
  section_title: string;
  level: number;
  start_page: number;
  end_page: number;
}

export interface TopicSummary {
  id: string;
  collection_id: string;
  name: string;
  is_user_edited: boolean;
  document_count: number;
  section_count: number;
  created_at: string;
  updated_at: string;
}

export interface TopicSource {
  document_id: string;
  document_filename: string;
  section_title: string;
  level: number;
  start_page: number;
  end_page: number;
  method: string;
}

export interface RefreshResponse {
  created: number;
  removed: number;
  total: number;
}

// ---- Practice Questions ----

export type QuestionKind = 'mcq' | 'short_answer' | 'practice';

export interface QuestionOrigin {
  document_id: string;
  document_filename: string;
  page_number: number;
}

export interface QuestionSource extends QuestionOrigin {
  chunk_id: string | null;
  excerpt: string;
}

export interface QuestionResponse {
  id: string;
  collection_id: string;
  kind: QuestionKind;
  question: string;
  options: string[] | null;
  topic_id: string | null;
  source: QuestionOrigin;
  created_at: string;
}

export interface QuestionAnswer {
  id: string;
  kind: QuestionKind;
  correct_index: number | null;
  answer: string;
  explanation: string;
  source: QuestionSource;
}

export interface AttemptResponse {
  id: string;
  question_id: string;
  is_correct: boolean;
  score: number;
  selected_index: number | null;
  response_text: string | null;
  created_at: string;
  kind: QuestionKind;
  correct_index: number | null;
  correct_answer: string;
  explanation: string;
  source: QuestionSource;
}

export interface AttemptSummary {
  id: string;
  question_id: string;
  is_correct: boolean;
  score: number;
  selected_index: number | null;
  response_text: string | null;
  created_at: string;
}

// ---- Question Generation ----

export interface GenerateResponse {
  requested: number;
  created: number;
  skipped_duplicates: number;
  rejected: number;
  model: string;
  questions: QuestionResponse[];
}

// ---- Document Chat ----

export interface ChatSource {
  source_id: string;
  chunk_id: string | null;
  document_id: string;
  document_filename: string;
  page_number: number;
  score: number | null;
  content: string;
}

export interface ChatVerification {
  citations_valid: boolean;
  faithful: boolean;
  supported_ratio: number;
}

export type ChatStatus =
  | 'answered'
  | 'unverified'
  | 'insufficient_evidence';

export interface ChatMessage {
  id: string;
  document_id: string;
  role: 'user' | 'assistant';
  content: string;
  status: ChatStatus | null;
  note: string | null;
  top_score: number | null;
  topic_id: string | null;
  model: string | null;
  sources: ChatSource[];
  verification: ChatVerification | null;
  created_at: string;
}

export interface ChatExchangeResponse {
  user_message: ChatMessage;
  assistant_message: ChatMessage;
}

// ---- Insights ----

export type CoverageStatus = 'not_started' | 'needs_review' | 'on_track' | 'mastered';

export interface TopicCoverage {
  topic_id: string | null;
  topic_name: string;
  start_page: number | null;
  end_page: number | null;
  questions_total: number;
  questions_attempted: number;
  attempts: number;
  correct: number;
  accuracy: number;
  status: CoverageStatus;
}

export interface DailyProgress {
  date: string;
  attempts: number;
  correct: number;
}

export interface InsightsResponse {
  topics_total: number;
  topics_covered: number;
  current_streak_days: number;
  topics: TopicCoverage[];
  daily: DailyProgress[];
}