//frontend/src/components/chat/ChatBubble.tsx
import { motion } from 'framer-motion';
import { Check, Pencil, X } from 'lucide-react';
import { useState, type KeyboardEvent } from 'react';
import type { ChatMessage } from '../../api/types';
import { parseCitations } from '../../lib/citations';
import SourcePanel from './SourcePanel';

const MAX_QUESTION_CHARS = 1000;

function AssistantContent({ message }: { message: ChatMessage }) {
  const [open, setOpen] = useState(false);
  const bySource = new Map(message.sources.map((s) => [s.source_id, s]));

  function jump(sourceId: string) {
    setOpen(true);
    requestAnimationFrame(() => document.getElementById(`source-${message.id}-${sourceId}`)?.focus());
  }

  if (message.status === 'insufficient_evidence') {
    return (
      <div className="flex flex-col gap-1.5">
        <span className="self-start text-xs px-2 py-0.5 rounded-full bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-400 font-display font-semibold">Not enough evidence</span>
        <p className="text-sm font-body leading-relaxed whitespace-pre-wrap">{message.content}</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2">
      {message.status === 'unverified' ? (
        <div className="flex items-start gap-2 text-xs rounded-xl px-3 py-2 bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-400" role="status">
          <span aria-hidden="true">⚠️</span>
          <span><span className="sr-only">Warning: </span>{message.note ?? 'Some statements could not be verified. Treat this answer with caution.'}</span>
        </div>
      ) : null}

      <div className="text-sm font-body leading-relaxed break-words">
        {message.content.split('\n').filter(Boolean).map((line, i) => (
          <p key={i} className="my-1">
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
                        onClick={() => jump(sid)}
                        aria-label={s ? `Source ${sid}: ${s.document_filename}, page ${s.page_number}` : `Source ${sid} (not found)`}
                        className="mx-0.5 px-1.5 py-0 rounded-md bg-brand-50 dark:bg-brand-500/20 text-brand-600 dark:text-brand-300 text-xs font-bold hover:bg-brand-100 dark:hover:bg-brand-500/30 transition-colors"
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

      <SourcePanel messageId={message.id} sources={message.sources} open={open} onOpenChange={setOpen} />

      {message.verification ? (
        <p className="text-xs text-slate-400">
          Citations valid: {message.verification.citations_valid ? '✓' : '✕'} · wording found in sources: {message.verification.faithful ? '✓' : '✕'}. This check compares wording only.
        </p>
      ) : null}
    </div>
  );
}

interface Props {
  message: ChatMessage;
  onEdit?: (message: ChatMessage, text: string) => void;
  disabled?: boolean;
}

export default function ChatBubble({ message, onEdit, disabled = false }: Props) {
  const isUser = message.role === 'user';
  const [editing, setEditing] = useState(false);
  const [editVal, setEditVal] = useState(message.content);
  const [editError, setEditError] = useState<string | null>(null);

  const submit = () => {
    const trimmed = editVal.trim();
    if (!trimmed) {
      setEditError('Enter a question.');
      return;
    }
    if (trimmed.length > MAX_QUESTION_CHARS) {
      setEditError(`Use at most ${MAX_QUESTION_CHARS} characters.`);
      return;
    }
    setEditError(null);
    onEdit?.(message, trimmed); // always re-ask, even if the text is unchanged
    setEditing(false);
  };
  const cancel = () => {
    setEditVal(message.content);
    setEditError(null);
    setEditing(false);
  };
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); }
    if (e.key === 'Escape') cancel();
  };

  return (
    <motion.article initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className={`flex items-end gap-3 ${isUser ? 'flex-row-reverse' : ''}`}>
      <div aria-hidden="true" className={`w-8 h-8 rounded-xl flex items-center justify-center text-xs font-bold flex-shrink-0 ${isUser ? 'bg-slate-200 dark:bg-slate-700 text-slate-600 dark:text-slate-300' : 'bg-brand-gradient text-white shadow-glow'}`}>
        {isUser ? 'U' : 'AI'}
      </div>

      <div className={`max-w-[78%] min-w-0 ${isUser ? 'items-end' : 'items-start'} flex flex-col gap-1.5 group`}>
        {editing ? (
          <div className="w-full min-w-[260px]">
            <label htmlFor={`edit-${message.id}`} className="sr-only">Edit your question</label>
            <textarea
              id={`edit-${message.id}`}
              value={editVal}
              onChange={(e) => { setEditVal(e.target.value); setEditError(null); }}
              onKeyDown={onKey}
              rows={3}
              autoFocus
              aria-invalid={editError ? true : undefined}
              aria-describedby={`edit-${message.id}-hint`}
              className={`w-full px-4 py-3 rounded-2xl border-2 bg-white dark:bg-slate-800 text-sm font-body text-slate-800 dark:text-slate-100 outline-none resize-none ${editError ? 'border-red-400' : 'border-brand-500'}`}
            />
            <p id={`edit-${message.id}-hint`} className={`text-xs mt-1 ${editError ? 'text-red-400' : 'text-slate-400'}`} role={editError ? 'alert' : undefined}>
              {editError ?? 'This question and every message after it will be replaced.'}
            </p>
            <div className="flex gap-2 mt-2 justify-end">
              <button type="button" onClick={cancel} className="flex items-center gap-1 px-3 py-1.5 rounded-xl text-xs bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-600 transition-colors font-display font-semibold">
                <X size={12} aria-hidden="true" /> Cancel
              </button>
              <button type="button" onClick={submit} disabled={!editVal.trim()} className="flex items-center gap-1 px-3 py-1.5 rounded-xl text-xs bg-brand-gradient text-white shadow-glow disabled:opacity-50 font-display font-semibold">
                <Check size={12} aria-hidden="true" /> Save and re-ask
              </button>
            </div>
          </div>
        ) : (
          <div className={`relative px-5 py-3.5 rounded-2xl min-w-0 ${isUser ? 'bg-brand-gradient text-white rounded-br-sm shadow-glow' : 'glass rounded-bl-sm text-slate-800 dark:text-slate-100'}`}>
            {isUser && onEdit ? (
              <button
                type="button"
                disabled={disabled}
                onClick={() => { setEditVal(message.content); setEditError(null); setEditing(true); }}
                aria-label={`Edit question: ${message.content.slice(0, 40)}`}
                title="Edit question"
                className="absolute -top-2 -left-2 w-7 h-7 rounded-lg bg-white dark:bg-slate-700 shadow-md flex items-center justify-center text-slate-500 dark:text-slate-300 hover:text-brand-500 opacity-100 md:opacity-0 md:group-hover:opacity-100 focus:opacity-100 transition-all z-10 disabled:hidden"
              >
                <Pencil size={12} aria-hidden="true" />
              </button>
            ) : null}
            {isUser ? <p className="text-sm font-body leading-relaxed whitespace-pre-wrap break-words">{message.content}</p> : <AssistantContent message={message} />}
          </div>
        )}
      </div>
    </motion.article>
  );
}