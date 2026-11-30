//frontend/src/features/session/ChatPanel.tsx
import { BookOpen, Send, Trash2 } from 'lucide-react';
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
} from 'react';

import {
  askDocument,
  askPracticeQuestion,
  clearChat,
  editChatMessage,
  getChatHistory,
} from '../../api/endpoints';
import { ApiError, describeError } from '../../api/errors';
import type { ChatMessage } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import ChatBubble from '../../components/chat/ChatBubble';
import TypingIndicator from '../../components/chat/TypingIndicator';
import { ResourceBody } from '../../components/ResourceBody';
import { Button } from '../../components/ui/Button';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { Notice } from '../../components/ui/Notice';
import { useCooldown } from '../../hooks/useCooldown';
import { useResource } from '../../hooks/useResource';
import { PracticePanel, type PracticeItem } from './PracticePanel';
import { TopicBar } from './TopicBar';

const TOP_K = 5;
const COOLDOWN_MS = 15_000;
const MAX_LEN = 1000;

interface Props {
  collectionId: string;
  documentId: string;
  documentTitle: string;
  topicId: string;
  topics: [string, string][];
  onTopicChange: (id: string) => void;
}

/** StudyMate "Study Chat" for one PDF: focus bar, messages, practice questions, input. */
export function ChatPanel({
  collectionId,
  documentId,
  documentTitle,
  topicId,
  topics,
  onTopicChange,
}: Props) {
  const api = useApi();

  const load = useCallback(
    (signal: AbortSignal) =>
      getChatHistory(api, documentId, { limit: 200, offset: 0 }, signal),
    [api, documentId],
  );

  const { state, reload, refresh } = useResource(load);

  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<{
    text: string;
    baseCount: number;
  } | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null);

  const { cooling, start } = useCooldown(COOLDOWN_MS);
  const endRef = useRef<HTMLDivElement>(null);

  const count = state.status === 'success' ? state.data.items.length : 0;
  const showPending = pending !== null && count === pending.baseCount;

  // While an edit is regenerated, hide the old question and everything after it right away.
  const visibleItems = (items: ChatMessage[]) => {
    if (!editing) return items;
    const index = items.findIndex((m) => m.id === editing.id);
    return index < 0 ? items : items.slice(0, index);
  };

  // The edit is finished (or failed) once the old message is gone from the history or an error shows.
  useEffect(() => {
    if (!editing) return;
    if (error) setEditing(null);
    else if (state.status === 'success' && !state.data.items.some((m) => m.id === editing.id)) setEditing(null);
  }, [editing, error, state]);
  const tooLong = input.length > MAX_LEN;

  useEffect(() => {
    endRef.current?.scrollIntoView?.({
      behavior: 'smooth',
      block: 'nearest',
    });
  }, [count, busy]);

  /** Runs one LLM-backed call. Never retried automatically; rate limits start a cooldown. */
  async function run(
    action: () => Promise<unknown>,
    onDone?: () => void,
    pendingText?: string,
  ) {
    if (busy || cooling) return;

    setBusy(true);
    setError(null);
    setPending(
      pendingText ? { text: pendingText, baseCount: count } : null,
    );

    try {
      await action();
      onDone?.();
      refresh();
    } catch (e) {
      setPending(null);
      setError(describeError(e));

      if (
        e instanceof ApiError &&
        (e.code === 'llm_rate_limited' || e.code === 'rate_limited')
      ) {
        start();
      }
    } finally {
      setBusy(false);
    }
  }

  function send(override?: string) {
    const text = (override ?? input).trim();

    if (!text || busy || cooling) return;
    if (text.length > MAX_LEN) return;

    if (override === undefined) {
      setInput('');
    }

    void run(
      () =>
        askDocument(api, documentId, {
          question: text,
          topK: TOP_K,
          topicId: topicId || undefined,
        }),
      undefined,
      text,
    );
  }

  function edit(message: ChatMessage, text: string) {
    if (busy || cooling) return;
    setEditing({ id: message.id, text });
    void run(() =>
      editChatMessage(api, documentId, message.id, {
        question: text,
        topK: TOP_K,
        topicId: topicId || undefined,
      }),
    );
  }

  /**
   * Fetches the stored practice question's answer using its ID.
   * The question text is displayed as the pending user message.
   */
  function askPractice(item: PracticeItem) {
    void run(
      () => askPracticeQuestion(api, documentId, item.id),
      undefined,
      item.text,
    );
  }

  async function clear() {
    setBusy(true);
    setPending(null);

    try {
      await clearChat(api, documentId);
      refresh();
    } catch (e) {
      setError(describeError(e));
    } finally {
      setBusy(false);
      setConfirmClear(false);
    }
  }

  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (
      e.key === 'Enter' &&
      !e.shiftKey &&
      !e.nativeEvent.isComposing
    ) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div className="flex-1 flex flex-col overflow-hidden min-w-0 min-h-0">
      <TopicBar
        topics={topics}
        value={topicId}
        onChange={onTopicChange}
        actions={
          count > 0 ? (
            <button
              type="button"
              onClick={() => setConfirmClear(true)}
              disabled={busy}
              className="flex items-center gap-1.5 text-xs font-display font-semibold text-slate-400 hover:text-red-400 transition-colors disabled:opacity-40"
            >
              <Trash2 size={13} aria-hidden="true" />
              Clear conversation
            </button>
          ) : null
        }
      />

      <div className="flex-1 overflow-y-auto px-4 md:px-6 py-6 flex flex-col gap-5 mesh-bg min-h-0">
        <ResourceBody state={state} reload={reload}>
          {(page) =>
            page.items.length === 0 && !showPending ? (
              <div className="flex flex-col items-center justify-center h-full text-center gap-4 my-auto">
                <div
                  className="w-16 h-16 rounded-2xl bg-brand-gradient flex items-center justify-center shadow-glow"
                  aria-hidden="true"
                >
                  <BookOpen size={28} className="text-white" />
                </div>

                <div>
                  <p className="font-display font-bold text-lg text-slate-700 dark:text-slate-200 break-words">
                    {documentTitle}
                  </p>

                  <p className="text-slate-400 text-sm mt-1">
                    Ask anything about this document. Follow-ups such as
                    “explain that more simply” work too.
                  </p>
                </div>
              </div>
            ) : (
              <div
                role="log"
                aria-label="Conversation"
                className="flex flex-col gap-5"
              >
                {visibleItems(page.items).map((m) => (
                  <ChatBubble
                    key={m.id}
                    message={m}
                    onEdit={edit}
                    disabled={busy || cooling}
                  />
                ))}

                {editing ? (
                  <ChatBubble message={pendingMessage(editing.text, documentId)} />
                ) : null}

                {showPending && pending ? (
                  <ChatBubble
                    message={pendingMessage(pending.text, documentId)}
                  />
                ) : null}

                {busy && <TypingIndicator />}
              </div>
            )
          }
        </ResourceBody>

        {error ? <Notice kind="error">{error}</Notice> : null}

        <div ref={endRef} />
      </div>

      <PracticePanel
        key={`${documentId}:${topicId}`}
        collectionId={collectionId}
        documentId={documentId}
        topicId={topicId}
        topicName={topics.find(([id]) => id === topicId)?.[1]}
        onAsk={askPractice}
        chatLoading={busy || cooling}
      />

      <div className="px-4 py-4 border-t border-slate-100 dark:border-slate-700 bg-white/80 dark:bg-surface-darkcard/80 backdrop-blur-xl flex-shrink-0">
        <div
          className={`flex items-end gap-3 bg-surface-light dark:bg-slate-800 rounded-2xl p-2 shadow-neu-inset dark:shadow-none border-2 transition-all ${
            tooLong
              ? 'border-red-400'
              : 'border-transparent focus-within:border-brand-500'
          }`}
        >
          <textarea
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={onKey}
            placeholder="Ask anything about your document..."
            aria-label="Your question"
            aria-invalid={tooLong ? true : undefined}
            disabled={busy}
            className="flex-1 bg-transparent px-3 py-2 text-sm font-body text-slate-800 dark:text-slate-100 placeholder:text-slate-400 outline-none resize-none max-h-32 leading-relaxed [field-sizing:content]"
            style={{ scrollbarWidth: 'none' }}
          />

          <Button
            onClick={() => send()}
            disabled={!input.trim() || busy || cooling || tooLong}
            loading={busy}
            aria-label={cooling ? 'Please wait a moment' : 'Send'}
            className="!w-10 !h-10 !p-0 !rounded-xl flex-shrink-0"
            icon={<Send size={16} aria-hidden="true" />}
          />
        </div>

        <p
          className={`text-xs text-center mt-2 font-body ${
            tooLong ? 'text-red-400' : 'text-slate-400'
          }`}
          role={tooLong ? 'alert' : undefined}
        >
          {tooLong
            ? `Use at most ${MAX_LEN} characters.`
            : cooling
              ? 'Please wait a moment…'
              : 'Answers use only this document and cite its pages · Enter to send · Shift+Enter for new line'}
        </p>
      </div>

      {confirmClear ? (
        <ConfirmDialog
          title="Clear this conversation?"
          message="All messages about this document will be permanently deleted."
          confirmLabel="Clear conversation"
          busy={busy}
          onConfirm={() => void clear()}
          onCancel={() => setConfirmClear(false)}
        />
      ) : null}
    </div>
  );
}

function pendingMessage(text: string, documentId: string): ChatMessage {
  return {
    id: 'pending',
    document_id: documentId,
    role: 'user',
    content: text,
    status: null,
    note: null,
    top_score: null,
    topic_id: null,
    model: null,
    sources: [],
    verification: null,
    created_at: new Date().toISOString(),
  };
}
