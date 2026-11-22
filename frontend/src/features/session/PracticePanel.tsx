//frontend/src/features/session/PracticePanel.tsx

import { AnimatePresence, motion } from 'framer-motion';
import {
  ChevronDown,
  ChevronRight,
  Lightbulb,
  MessageSquare,
  RefreshCw,
} from 'lucide-react';
import { useState } from 'react';

import { generateQuestions, listQuestions } from '../../api/endpoints';
import { ApiError, describeError } from '../../api/errors';
import { useApi } from '../../auth/ApiProvider';
import { useCooldown } from '../../hooks/useCooldown';

function shuffle<T>(items: T[]): T[] {
  const out = [...items];

  for (let i = out.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [out[i], out[j]] = [out[j]!, out[i]!];
  }

  return out;
}

const EXPECTED = 5;

/** Placeholder row shown while questions are generated (this can take up to a minute). */
function SkeletonRow({ index }: { index: number }) {
  const widths = ['90%', '100%', '85%', '95%', '80%'];

  return (
    <div className="flex items-start gap-2 px-3 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-100 dark:border-slate-700 animate-pulse">
      <div className="w-4 h-4 rounded-md bg-slate-200 dark:bg-slate-600 flex-shrink-0 mt-0.5" />
      <div className="flex-1 space-y-1.5 py-0.5">
        <div
          className="h-2.5 rounded bg-slate-200 dark:bg-slate-600"
          style={{ width: widths[index % widths.length] }}
        />
        <div className="h-2.5 rounded bg-slate-200 dark:bg-slate-600 w-3/5" />
      </div>
    </div>
  );
}

export interface PracticeItem {
  id: string;
  text: string;
}

interface Props {
  collectionId: string;
  documentId: string;
  topicId: string;
  onAsk: (item: PracticeItem) => void;
  chatLoading: boolean;
}

/** Collapsible "Practice Questions" strip above the chat input. Click a question to ask it. */
export function PracticePanel({
  collectionId,
  documentId,
  topicId,
  onAsk,
  chatLoading,
}: Props) {
  const api = useApi();

  const [open, setOpen] = useState(false);
  const [questions, setQuestions] = useState<PracticeItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const { cooling, start } = useCooldown(15_000);

  const load = async () => {
    if (loading || cooling) return;

    setLoading(true);
    setError('');
    setOpen(true);

    try {
      const generated = await generateQuestions(api, collectionId, {
        kind: 'mcq',
        count: 5,
        topicId: topicId || undefined,
        documentId,
      });

      let items: PracticeItem[] = generated.questions.map((q) => ({
        id: q.id,
        text: q.question,
      }));

      if (items.length < EXPECTED) {
        try {
          const existing = await listQuestions(api, collectionId, {
            limit: 100,
            offset: 0,
            documentId,
            topicId: topicId || undefined,
            kind: 'mcq',
          });

          const have = new Set(items.map((item) => item.id));

          const extra = existing.items
            .filter((q) => !have.has(q.id))
            .map((q) => ({
              id: q.id,
              text: q.question,
            }));

          items = [...items, ...shuffle(extra)].slice(0, EXPECTED);
        } catch {
          /* Keep what was generated. */
        }
      }

      if (items.length === 0) {
        setError('No new questions could be made. Try another topic.');
      }

      setQuestions(items);
      setOpen(true);
    } catch (e) {
      setError(describeError(e));

      if (
        e instanceof ApiError &&
        (e.code === 'llm_rate_limited' || e.code === 'rate_limited')
      ) {
        start();
      }

      setOpen(true);
    } finally {
      setLoading(false);
    }
  };

  const handleToggle = () => {
    if (!open && questions.length === 0 && !error) {
      void load();
    } else {
      setOpen((previous) => !previous);
    }
  };

  return (
    <div className="border-t border-slate-100 dark:border-slate-700 bg-white/95 dark:bg-surface-darkcard/95 backdrop-blur-xl flex-shrink-0">
      <div className="flex items-center justify-between px-4 py-2.5 hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
        <button
          type="button"
          onClick={handleToggle}
          aria-expanded={open}
          className="flex flex-1 items-center gap-2 text-left group"
        >
          <Lightbulb
            size={14}
            className="text-brand-500"
            aria-hidden="true"
          />

          <span className="text-xs font-display font-semibold text-slate-500 dark:text-slate-400 group-hover:text-brand-600 dark:group-hover:text-brand-400">
            Practice Questions
          </span>

          {questions.length > 0 && (
            <span className="text-xs bg-brand-100 dark:bg-brand-500/20 text-brand-600 dark:text-brand-400 px-1.5 py-0.5 rounded-full font-bold">
              {questions.length}
            </span>
          )}

          {loading && (
            <span
              className="w-3 h-3 border-2 border-brand-400 border-t-transparent rounded-full animate-spin"
              role="status"
              aria-label="Generating questions"
            />
          )}
        </button>

        <div className="flex items-center gap-2">
          {questions.length > 0 && !loading && (
            <button
              type="button"
              onClick={() => void load()}
              disabled={cooling}
              aria-label="Refresh questions"
              title="Refresh questions"
              className="p-1 rounded-lg hover:bg-brand-100 dark:hover:bg-brand-500/20 text-slate-400 hover:text-brand-500 transition-colors disabled:opacity-40"
            >
              <RefreshCw size={12} aria-hidden="true" />
            </button>
          )}

          {open ? (
            <ChevronDown
              size={13}
              className="text-slate-400"
              aria-hidden="true"
            />
          ) : (
            <ChevronRight
              size={13}
              className="text-slate-400"
              aria-hidden="true"
            />
          )}
        </div>
      </div>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.18 }}
            className="overflow-hidden"
          >
            <div
              className="px-4 pb-3 max-h-52 overflow-y-auto"
              style={{ scrollbarWidth: 'thin' }}
            >
              {error && (
                <p
                  role="alert"
                  className="text-xs text-red-400 mb-2 bg-red-50 dark:bg-red-500/10 px-3 py-2 rounded-xl"
                >
                  {error}
                </p>
              )}

              {loading ? (
                <div
                  className="flex flex-col gap-1.5"
                  aria-hidden="true"
                >
                  {Array.from({ length: EXPECTED }).map((_, i) => (
                    <SkeletonRow key={i} index={i} />
                  ))}
                </div>
              ) : null}

              <div className="flex flex-col gap-1.5">
                {!loading &&
                  questions.map((q, i) => (
                    <motion.button
                      type="button"
                      key={q.id}
                      initial={{ opacity: 0, x: -6 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: i * 0.04 }}
                      onClick={() => onAsk(q)}
                      disabled={chatLoading}
                      className="w-full text-left px-3 py-2.5 rounded-xl bg-brand-50 dark:bg-brand-500/10 hover:bg-brand-100 dark:hover:bg-brand-500/20 border border-brand-100 dark:border-brand-500/20 hover:border-brand-300 transition-all group disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      <div className="flex items-start gap-2">
                        <span
                          className="w-4 h-4 rounded-md bg-brand-gradient text-white text-xs flex items-center justify-center flex-shrink-0 mt-0.5 font-bold"
                          aria-hidden="true"
                        >
                          {i + 1}
                        </span>

                        <span className="text-xs font-body text-slate-700 dark:text-slate-300 group-hover:text-brand-700 dark:group-hover:text-brand-300 leading-relaxed flex-1">
                          {q.text}
                        </span>

                        <MessageSquare
                          size={11}
                          className="text-brand-400 opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0 mt-0.5"
                          aria-hidden="true"
                        />
                      </div>
                    </motion.button>
                  ))}
              </div>

              {!loading &&
                questions.length > 0 &&
                questions.length < EXPECTED && (
                  <p className="text-xs text-slate-400 text-center mt-2">
                    {questions.length} of {EXPECTED} questions generated
                  </p>
                )}

              {questions.length > 0 && (
                <div className="flex justify-end mt-2">
                  <button
                    type="button"
                    onClick={() => void load()}
                    disabled={loading || cooling}
                    className="text-xs text-brand-500 hover:text-brand-600 font-display font-semibold flex items-center gap-1 disabled:opacity-40"
                  >
                    <RefreshCw size={10} aria-hidden="true" />
                    {cooling ? 'Please wait a moment…' : 'New questions'}
                  </button>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
