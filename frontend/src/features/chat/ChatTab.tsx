// frontend/src/features/chat/ChatTab.tsx
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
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

  const load = useCallback(
    (signal: AbortSignal) =>
      getChatHistory(
        api,
        documentId,
        { limit: 200, offset: 0 },
        signal,
      ),
    [api, documentId],
  );

  const { state, reload, refresh } = useResource(load);

  const [question, setQuestion] = useState('');
  const [formError, setFormError] = useState<string | undefined>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState('');
  const [editError, setEditError] = useState<string | undefined>();

  const [confirmClear, setConfirmClear] = useState(false);

  const { cooling, start } = useCooldown(COOLDOWN_MS);
  const endRef = useRef<HTMLDivElement>(null);

  const count =
    state.status === 'success' ? state.data.items.length : 0;

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: 'nearest' });
  }, [count]);

  /** Runs one LLM-backed call. Never retried automatically; rate limits start a cooldown. */
  async function run(
    action: () => Promise<unknown>,
    onDone: () => void,
  ) {
    if (busy || cooling) return;

    setBusy(true);
    setError(null);

    try {
      await action();
      onDone();
      refresh();
    } catch (e) {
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

    void run(
      () =>
        askDocument(api, documentId, {
          question: question.trim(),
          topK: TOP_K,
          topicId: topicId || undefined,
        }),
      () => setQuestion(''),
    );
  }

  function saveEdit(event: FormEvent) {
    event.preventDefault();

    if (!editingId) return;

    const problem = validate(editText);
    setEditError(problem);

    if (problem) return;

    void run(
      () =>
        editChatMessage(api, documentId, editingId, {
          question: editText.trim(),
          topK: TOP_K,
          topicId: topicId || undefined,
        }),
      () => setEditingId(null),
    );
  }

  async function clear() {
    setBusy(true);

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
    <div className="stack">
      <ResourceBody state={state} reload={reload}>
        {(page) =>
          page.items.length === 0 ? (
            <>
              <div className="empty">
                <p>
                  <strong>No messages yet.</strong>
                </p>
                <p>
                  Ask a question about this document. Follow-ups such as
                  “explain that more simply” work too.
                </p>
              </div>

              <div className="chat">
                {afterMessages}
              </div>
            </>
          ) : (
            <div
              className="chat"
              role="log"
              aria-label="Conversation"
            >
              {page.items.map((m) => (
                <article
                  key={m.id}
                  className={`chat__msg chat__msg--${m.role}`}
                >
                  <div className="chat__meta">
                    <strong>
                      {m.role === 'user' ? 'You' : 'Assistant'}
                    </strong>

                    <span className="muted">
                      {formatDate(m.created_at)}
                    </span>
                  </div>

                  {m.role === 'assistant' ? (
                    <AssistantBody message={m} />
                  ) : editingId === m.id ? (
                    <form
                      className="form"
                      onSubmit={saveEdit}
                      noValidate
                    >
                      <TextField
                        label="Edit your question"
                        multiline
                        value={editText}
                        onChange={(e) =>
                          setEditText(e.target.value)
                        }
                        error={editError}
                        hint="This question and every message after it will be replaced."
                      />

                      <div className="form__actions">
                        <Button
                          type="submit"
                          variant="primary"
                          disabled={busy || cooling}
                        >
                          {busy ? 'Thinking…' : 'Save and re-ask'}
                        </Button>

                        <Button
                          onClick={() => setEditingId(null)}
                          disabled={busy}
                        >
                          Cancel
                        </Button>
                      </div>
                    </form>
                  ) : (
                    <>
                      <p className="passage__text">{m.content}</p>

                      <div>
                        <Button
                          disabled={busy}
                          onClick={() => {
                            setEditingId(m.id);
                            setEditText(m.content);
                            setEditError(undefined);
                          }}
                          aria-label={`Edit question: ${m.content.slice(0, 40)}`}
                        >
                          Edit
                        </Button>
                      </div>
                    </>
                  )}
                </article>
              ))}

              {afterMessages}

              <div ref={endRef} />
            </div>
          )
        }
      </ResourceBody>

      {error ? <Notice kind="error">{error}</Notice> : null}

      <form className="form" onSubmit={submit} noValidate>
        <TextField
          label="Your question"
          multiline
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          error={formError}
          hint="Answers use only this document and cite its pages."
        />

        <div className="form__actions">
          <Button
            type="submit"
            variant="primary"
            disabled={busy || cooling}
          >
            {busy
              ? 'Thinking… this can take up to a minute'
              : cooling
                ? 'Please wait a moment…'
                : 'Send'}
          </Button>

          {actions}

          {count > 0 ? (
            <Button
              variant="danger"
              onClick={() => setConfirmClear(true)}
              disabled={busy}
            >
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
