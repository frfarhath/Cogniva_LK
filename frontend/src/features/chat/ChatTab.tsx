// frontend/src/features/chat/ChatTab.tsx
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  useId,
  type FormEvent,
  type KeyboardEvent,
  type ReactNode,
} from 'react';

import {
  askDocument,
  clearChat,
  editChatMessage,
  getChatHistory,
} from '../../api/endpoints';

import { ApiError, describeError } from '../../api/errors';
import type { ChatMessage } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { Button } from '../../components/ui/Button';
import { Icon } from '../../components/ui/Icon';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { Notice } from '../../components/ui/Notice';
import { TextField } from '../../components/ui/TextField';
import { useCooldown } from '../../hooks/useCooldown';
import { useResource } from '../../hooks/useResource';
import { parseCitations } from '../../lib/citations';
import { formatDate } from '../../lib/format';
import { PassageCard } from '../search/PassageCard';
import '../features.css';
import './chat.css';

const TOP_K = 5;
const COOLDOWN_MS = 15_000;

export function AssistantBody({ message }: { message: ChatMessage }) {
  const [open, setOpen] = useState(false);

  const bySource = new Map(
    message.sources.map((s) => [s.source_id, s]),
  );

  function jump(sourceId: string) {
    setOpen(true);

    requestAnimationFrame(() =>
      document
        .getElementById(`source-${message.id}-${sourceId}`)
        ?.focus(),
    );
  }

  if (message.status === 'insufficient_evidence') {
    return <Notice kind="info">{message.content}</Notice>;
  }

  return (
    <div className="stack">
      {message.status === 'unverified' ? (
        <Notice kind="warning">
          {message.note ??
            'Some statements could not be verified. Treat this answer with caution.'}
        </Notice>
      ) : null}

      <div className="answer-text">
        {message.content
          .split('\n')
          .filter(Boolean)
          .map((line, i) => (
            <p key={i}>
              {parseCitations(line).map((seg, j) =>
                seg.type === 'text' ? (
                  <span key={j}>{seg.value}</span>
                ) : (
                  <span key={j}>
                    {seg.ids.map((sid) => {
                      const s = bySource.get(sid);

                      return (
                        <button
                          key={sid}
                          type="button"
                          className="cite"
                          onClick={() => jump(sid)}
                          aria-label={
                            s
                              ? `Source ${sid}: ${s.document_filename}, page ${s.page_number}`
                              : `Source ${sid} (not found)`
                          }
                        >
                          {sid}
                        </button>
                      );
                    })}
                  </span>
                ),
              )}
            </p>
          ))}
      </div>

      {message.sources.length > 0 ? (
        <details
          open={open}
          onToggle={(e) => setOpen(e.currentTarget.open)}
        >
          <summary>Sources ({message.sources.length})</summary>

          <ul
            className="list"
            aria-label="Sources"
            style={{ marginTop: 'var(--space-3)' }}
          >
            {message.sources.map((s) => (
              <PassageCard
                key={s.source_id}
                id={`source-${message.id}-${s.source_id}`}
                label={s.source_id}
                filename={s.document_filename}
                page={s.page_number}
                score={s.score}
                content={s.content}
              />
            ))}
          </ul>
        </details>
      ) : null}

      {message.verification ? (
        <p className="muted">
          Citations valid:{' '}
          {message.verification.citations_valid ? '✓' : '✕'} · wording
          found in sources:{' '}
          {message.verification.faithful ? '✓' : '✕'}. This check
          compares wording only.
        </p>
      ) : null}
    </div>
  );
}

export function Conversation({
  documentId,
  topicId,
  actions,
  afterMessages,
}: {
  documentId: string;
  topicId: string;
  actions?: ReactNode;
  afterMessages?: ReactNode;
}) {
  const api = useApi();
  const inputId = useId();

  const load = useCallback(
    (signal: AbortSignal) =>
      getChatHistory(api, documentId, { limit: 200, offset: 0 }, signal),
    [api, documentId],
  );

  const { state, reload, refresh } = useResource(load);

  const [question, setQuestion] = useState('');
  const [formError, setFormError] = useState<string | undefined>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<{ text: string; baseCount: number } | null>(null);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState('');
  const [editError, setEditError] = useState<string | undefined>();

  const [confirmClear, setConfirmClear] = useState(false);

  const { cooling, start } = useCooldown(COOLDOWN_MS);
  const endRef = useRef<HTMLDivElement>(null);

  const count = state.status === 'success' ? state.data.items.length : 0;
  const showPending = pending !== null && count === pending.baseCount;

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: 'nearest' });
  }, [count, busy]);

  /** Runs one LLM-backed call. Never retried automatically; rate limits start a cooldown. */
  async function run(action: () => Promise<unknown>, onDone: () => void, pendingText?: string) {
    if (busy || cooling) return;

    setBusy(true);
    setError(null);
    setPending(pendingText ? { text: pendingText, baseCount: count } : null);

    try {
      await action();
      onDone();
      refresh();
    } catch (e) {
      setPending(null);
      setError(describeError(e));

      if (e instanceof ApiError && (e.code === 'llm_rate_limited' || e.code === 'rate_limited')) {
        start();
      }
    } finally {
      setBusy(false);
    }
  }

  function validate(text: string): string | undefined {
    if (!text.trim()) return 'Enter a question.';
    if (text.length > 1000) return 'Use at most 1000 characters.';
    return undefined;
  }

  function submit(event: FormEvent) {
    event.preventDefault();

    const problem = validate(question);
    setFormError(problem);

    if (problem) return;

    const text = question.trim();
    void run(
      () => askDocument(api, documentId, { question: text, topK: TOP_K, topicId: topicId || undefined }),
      () => setQuestion(''),
      text,
    );
  }

  function onComposerKey(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  }

  function saveEdit(event: FormEvent) {
    event.preventDefault();

    if (!editingId) return;

    const problem = validate(editText);
    setEditError(problem);

    if (problem) return;

    void run(
      () => editChatMessage(api, documentId, editingId, { question: editText.trim(), topK: TOP_K, topicId: topicId || undefined }),
      () => setEditingId(null),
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

  return (
    <div className="convo">
      <ResourceBody state={state} reload={reload}>
        {(page) => (
          <div className="chat" role="log" aria-label="Conversation">
            {page.items.length === 0 && !showPending ? (
              <div className="empty empty--chat">
                <span className="empty__icon"><Icon name="book" size={28} /></span>
                <p><strong>No messages yet.</strong></p>
                <p>
                  Ask a question about this document. Follow-ups such as
                  “explain that more simply” work too.
                </p>
              </div>
            ) : null}

            {page.items.map((m) => (
              <article key={m.id} className={`msg msg--${m.role}`}>
                <div className="msg__avatar" aria-hidden="true">{m.role === 'user' ? 'U' : 'AI'}</div>
                <div className="msg__main">
                  <div className="msg__meta">
                    <strong>{m.role === 'user' ? 'You' : 'Assistant'}</strong>
                    <span className="muted">{formatDate(m.created_at)}</span>
                  </div>

                  {m.role === 'assistant' ? (
                    <div className="msg__bubble">
                      <AssistantBody message={m} />
                    </div>
                  ) : editingId === m.id ? (
                    <form className="form msg__edit-form" onSubmit={saveEdit} noValidate>
                      <TextField
                        label="Edit your question"
                        multiline
                        value={editText}
                        onChange={(e) => setEditText(e.target.value)}
                        error={editError}
                        hint="This question and every message after it will be replaced."
                      />
                      <div className="form__actions">
                        <Button type="submit" variant="primary" disabled={busy || cooling}>
                          {busy ? 'Thinking…' : 'Save and re-ask'}
                        </Button>
                        <Button onClick={() => setEditingId(null)} disabled={busy}>Cancel</Button>
                      </div>
                    </form>
                  ) : (
                    <>
                      <div className="msg__bubble">
                        <p className="passage__text">{m.content}</p>
                      </div>
                      <Button
                        className="btn--sm"
                        disabled={busy}
                        onClick={() => {
                          setEditingId(m.id);
                          setEditText(m.content);
                          setEditError(undefined);
                        }}
                        aria-label={`Edit question: ${m.content.slice(0, 40)}`}
                      >
                        <Icon name="edit" size={14} /> Edit
                      </Button>
                    </>
                  )}
                </div>
              </article>
            ))}

            {showPending && pending ? (
              <article className="msg msg--user">
                <div className="msg__avatar" aria-hidden="true">U</div>
                <div className="msg__main">
                  <div className="msg__bubble"><p className="passage__text">{pending.text}</p></div>
                </div>
              </article>
            ) : null}

            {busy ? (
              <article className="msg msg--assistant">
                <div className="msg__avatar" aria-hidden="true">AI</div>
                <div className="msg__main">
                  <div className="msg__bubble typing" role="status">
                    <span className="typing__dot" />
                    <span className="typing__dot" />
                    <span className="typing__dot" />
                    <span className="muted">Thinking… this can take up to a minute</span>
                  </div>
                </div>
              </article>
            ) : null}

            {afterMessages}

            <div ref={endRef} />
          </div>
        )}
      </ResourceBody>

      {error ? <Notice kind="error">{error}</Notice> : null}

      <form className="composer" onSubmit={submit} noValidate>
        <div className={`composer__box${formError ? ' composer__box--error' : ''}`}>
          <textarea
            id={inputId}
            className="composer__input"
            rows={1}
            aria-label="Your question"
            aria-invalid={formError ? true : undefined}
            aria-describedby={`${inputId}-hint`}
            placeholder="Ask anything about your document..."
            value={question}
            disabled={busy}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={onComposerKey}
          />
          <button
            type="submit"
            className="composer__send"
            disabled={busy || cooling}
            aria-label={busy ? 'Thinking' : cooling ? 'Please wait a moment' : 'Send'}
          >
            {busy ? <span className="spinner" aria-hidden="true" /> : <Icon name="send" size={16} />}
          </button>
        </div>
        {formError ? <span className="field__error">{formError}</span> : null}
        <p id={`${inputId}-hint`} className="composer__hint">
          {cooling
            ? 'Please wait a moment…'
            : 'Answers use only this document and cite its pages · Enter to send · Shift+Enter for new line'}
        </p>

        <div className="form__actions">
          {actions}
          {count > 0 ? (
            <Button variant="danger" onClick={() => setConfirmClear(true)} disabled={busy}>
              Clear conversation
            </Button>
          ) : null}
        </div>
      </form>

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