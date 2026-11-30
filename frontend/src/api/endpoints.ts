// frontend/src/api/endpoints.ts
import type { ApiClient } from './client';
import { ApiError } from './errors';
import type {
  AttemptResponse,
  ChatExchangeResponse,
  ChatMessage,
  Collection,
  DocumentDetail,
  DocumentStats,
  DocumentStatusResponse,
  DocumentSummary,
  DocumentTopic,
  GenerateResponse,
  InsightsResponse,
  MeResponse,
  Page,
  ProgressResponse,
  QuestionAnswer,
  QuestionKind,
  QuestionResponse,
  ReadyResponse,
  UploadResponse,
} from './types';

export const API_PREFIX = '/api/v1';

/** AI calls (answers, question generation) can legitimately take a minute or two. */
const LLM_TIMEOUT_MS = 150_000;

const id = encodeURIComponent;

export interface PageParams {
  limit: number;
  offset: number;
}

export const getMe = (api: ApiClient, signal?: AbortSignal) =>
  api.get<MeResponse>(`${API_PREFIX}/me`, { signal });

/**
 * /health/ready returns a custom 503 response rather than the normal
 * API error envelope. Convert its not_ready response into a result.
 */
export async function getReadiness(
  api: ApiClient,
  signal?: AbortSignal,
): Promise<ReadyResponse> {
  try {
    return await api.get<ReadyResponse>('/health/ready', {
      auth: false,
      signal,
    });
  } catch (error) {
    if (error instanceof ApiError && error.status === 503) {
      const body = error.body as Partial<ReadyResponse> | undefined;

      if (body?.status === 'not_ready' && body.checks) {
        return body as ReadyResponse;
      }
    }

    throw error;
  }
}

// ---- Collections ----

export const listCollections = (
  api: ApiClient,
  { limit, offset }: PageParams,
  signal?: AbortSignal,
) =>
  api.get<Page<Collection>>(`${API_PREFIX}/collections`, {
    query: { limit, offset },
    signal,
  });

export const getCollection = (
  api: ApiClient,
  collectionId: string,
  signal?: AbortSignal,
) =>
  api.get<Collection>(
    `${API_PREFIX}/collections/${id(collectionId)}`,
    { signal },
  );

/** An empty description is omitted on create. */
export const createCollection = (
  api: ApiClient,
  input: { name: string; description: string },
) =>
  api.post<Collection>(`${API_PREFIX}/collections`, {
    json: {
      name: input.name,
      ...(input.description ? { description: input.description } : {}),
    },
  });

/** An empty description clears the stored description. */
export const updateCollection = (
  api: ApiClient,
  collectionId: string,
  input: { name: string; description: string },
) =>
  api.patch<Collection>(
    `${API_PREFIX}/collections/${id(collectionId)}`,
    { json: input },
  );

export const deleteCollection = (
  api: ApiClient,
  collectionId: string,
) =>
  api.delete<void>(
    `${API_PREFIX}/collections/${id(collectionId)}`,
  );

// ---- Documents ----

export const listDocuments = (
  api: ApiClient,
  collectionId: string,
  { limit, offset }: PageParams,
  signal?: AbortSignal,
) =>
  api.get<Page<DocumentSummary>>(
    `${API_PREFIX}/collections/${id(collectionId)}/documents`,
    {
      query: { limit, offset },
      signal,
    },
  );

export const getDocument = (
  api: ApiClient,
  documentId: string,
  signal?: AbortSignal,
) =>
  api.get<DocumentDetail>(
    `${API_PREFIX}/documents/${id(documentId)}`,
    { signal },
  );

export const getDocumentStats = (
  api: ApiClient,
  documentId: string,
  signal?: AbortSignal,
) =>
  api.get<DocumentStats>(
    `${API_PREFIX}/documents/${id(documentId)}/stats`,
    { signal },
  );

export const getDocumentProgress = (
  api: ApiClient,
  documentId: string,
  signal?: AbortSignal,
) =>
  api.get<ProgressResponse>(
    `${API_PREFIX}/documents/${id(documentId)}/progress`,
    { signal },
  );

/** Multipart field name is "files" (repeated). */
export const uploadDocuments = (
  api: ApiClient,
  collectionId: string,
  files: File[],
) => {
  const form = new FormData();

  for (const file of files) {
    form.append('files', file, file.name);
  }

  return api.post<UploadResponse>(
    `${API_PREFIX}/collections/${id(collectionId)}/documents`,
    {
      form,
      timeoutMs: 5 * 60_000,
    },
  );
};

export const reprocessDocument = (
  api: ApiClient,
  documentId: string,
) =>
  api.post<DocumentStatusResponse>(
    `${API_PREFIX}/documents/${id(documentId)}/reprocess`,
  );

export const deleteDocument = (
  api: ApiClient,
  documentId: string,
) =>
  api.delete<void>(
    `${API_PREFIX}/documents/${id(documentId)}`,
  );

// ---- Document topics ----

export const listDocumentTopics = (
  api: ApiClient,
  documentId: string,
  signal?: AbortSignal,
) =>
  api.get<DocumentTopic[]>(
    `${API_PREFIX}/documents/${id(documentId)}/topics`,
    { signal },
  );

// ---- Document chat ----

export interface ChatRequest {
  question: string;
  topK?: number;
  topicId?: string;
}

function chatRequestBody(input: ChatRequest) {
  return {
    question: input.question,
    top_k: input.topK ?? 5,
    ...(input.topicId ? { topic_id: input.topicId } : {}),
  };
}

export const getChatHistory = (
  api: ApiClient,
  documentId: string,
  { limit, offset }: PageParams,
  signal?: AbortSignal,
) =>
  api.get<Page<ChatMessage>>(
    `${API_PREFIX}/documents/${id(documentId)}/chat/history`,
    {
      query: { limit, offset },
      signal,
    },
  );

export const askDocument = (
  api: ApiClient,
  documentId: string,
  input: ChatRequest,
) =>
  api.post<ChatExchangeResponse>(
    `${API_PREFIX}/documents/${id(documentId)}/chat/ask`,
    { json: chatRequestBody(input), timeoutMs: LLM_TIMEOUT_MS },
  );

export const editChatMessage = (
  api: ApiClient,
  documentId: string,
  messageId: string,
  input: ChatRequest,
) =>
  api.put<ChatExchangeResponse>(
    `${API_PREFIX}/documents/${id(documentId)}/chat/messages/${id(messageId)}`,
    { json: chatRequestBody(input), timeoutMs: LLM_TIMEOUT_MS },
  );

export const clearChat = (
  api: ApiClient,
  documentId: string,
) =>
  api.delete<void>(
    `${API_PREFIX}/documents/${id(documentId)}/chat/messages`,
  );

// ---- Generated questions ----

export interface GenerateQuestionsInput {
  kind: QuestionKind;
  count: number;
  topicId?: string;
  documentId?: string;
}

export const generateQuestions = (
  api: ApiClient,
  collectionId: string,
  input: GenerateQuestionsInput,
) =>
  api.post<GenerateResponse>(
    `${API_PREFIX}/collections/${id(collectionId)}/questions/generate`,
    {
      json: {
        kind: input.kind,
        count: input.count,
        ...(input.topicId ? { topic_id: input.topicId } : {}),
        ...(input.documentId ? { document_id: input.documentId } : {}),
      },
      timeoutMs: LLM_TIMEOUT_MS,
    },
  );

export interface ListQuestionsParams extends PageParams {
  kind?: QuestionKind;
  documentId?: string;
  topicId?: string;
}

export const listQuestions = (
  api: ApiClient,
  collectionId: string,
  params: ListQuestionsParams,
  signal?: AbortSignal,
) =>
  api.get<Page<QuestionResponse>>(
    `${API_PREFIX}/collections/${id(collectionId)}/questions`,
    {
      query: {
        limit: params.limit,
        offset: params.offset,
        kind: params.kind,
        document_id: params.documentId,
        topic_id: params.topicId,
      },
      signal,
    },
  );

// ---- Question answers and attempts ----

export const getQuestionAnswer = (
  api: ApiClient,
  questionId: string,
  signal?: AbortSignal,
) =>
  api.get<QuestionAnswer>(
    `${API_PREFIX}/questions/${id(questionId)}/answer`,
    { signal },
  );

export interface SubmitAttemptInput {
  selectedIndex?: number;
  responseText?: string;
}

export const submitAttempt = (
  api: ApiClient,
  questionId: string,
  input: SubmitAttemptInput,
) =>
  api.post<AttemptResponse>(
    `${API_PREFIX}/questions/${id(questionId)}/attempts`,
    {
      json: {
        ...(input.selectedIndex !== undefined
          ? { selected_index: input.selectedIndex }
          : {}),
        ...(input.responseText !== undefined
          ? { response_text: input.responseText }
          : {}),
      },
    },
  );

export const askPracticeQuestion = (
  api: ApiClient,
  documentId: string,
  questionId: string,
) =>
  api.post<ChatExchangeResponse>(
    `${API_PREFIX}/documents/${id(documentId)}/chat/practice`,
    { json: { question_id: questionId } },
  );

export const getDocumentInsights = (
  api: ApiClient,
  documentId: string,
  signal?: AbortSignal,
) =>
  api.get<InsightsResponse>(
    `${API_PREFIX}/documents/${id(documentId)}/insights`,
    { signal },
  );