//frontend/src/features/session/QuizTab.tsx
import { AnimatePresence, motion } from 'framer-motion';
import { AlertCircle, BrainCircuit, CheckCircle, ChevronRight, RefreshCw, RotateCcw, Sparkles, Tag, Trophy, XCircle } from 'lucide-react';
import { useState } from 'react';

import { generateQuestions, listQuestions, submitAttempt } from '../../api/endpoints';
import { ApiError, describeError } from '../../api/errors';
import type { AttemptResponse, QuestionKind, QuestionResponse } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { Button } from '../../components/ui/Button';
import { SelectField } from '../../components/ui/SelectField';
import { TextField } from '../../components/ui/TextField';
import { useCooldown } from '../../hooks/useCooldown';

type Phase = 'setup' | 'quiz' | 'results';

function shuffle<T>(items: T[]): T[] {
  const out = [...items];
  for (let i = out.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [out[i], out[j]] = [out[j]!, out[i]!];
  }
  return out;
}

function ScoreRing({ score, total }: { score: number; total: number }) {
  const pct = total ? (score / total) * 100 : 0;
  const r = 40;
  const circ = 2 * Math.PI * r;
  const offset = circ - (pct / 100) * circ;
  return (
    <div className="relative w-28 h-28 flex items-center justify-center" role="img" aria-label={`Score ${score} of ${total}`}>
      <svg className="absolute inset-0 -rotate-90" viewBox="0 0 96 96" aria-hidden="true">
        <circle cx="48" cy="48" r={r} fill="none" strokeWidth="8" className="stroke-slate-200 dark:stroke-slate-700" />
        <motion.circle
          cx="48" cy="48" r={r} fill="none" stroke="url(#scoreGrad)" strokeWidth="8" strokeLinecap="round"
          strokeDasharray={circ} initial={{ strokeDashoffset: circ }} animate={{ strokeDashoffset: offset }} transition={{ duration: 1.2, ease: 'easeOut' }}
        />
        <defs>
          <linearGradient id="scoreGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" style={{ stopColor: 'rgb(var(--brand-start))' }} />
            <stop offset="100%" style={{ stopColor: 'rgb(var(--brand-end))' }} />
          </linearGradient>
        </defs>
      </svg>
      <div className="text-center">
        <p className="font-display font-bold text-2xl gradient-text">{score}</p>
        <p className="text-xs text-slate-400">of {total}</p>
      </div>
    </div>
  );
}

interface Props {
  collectionId: string;
  documentId: string;
  topicId: string;
  topics: [string, string][];
  onTopicChange: (id: string) => void;
  onAttemptSubmitted: () => void;
}

/** StudyMate "Quiz Mode" for one PDF: setup → question cards with instant feedback → results. */
export function QuizTab({ collectionId, documentId, topicId, topics, onTopicChange, onAttemptSubmitted }: Props) {
  const api = useApi();
  const [phase, setPhase] = useState<Phase>('setup');
  const [kind, setKind] = useState<QuestionKind>('mcq');
  const [count, setCount] = useState('5');
  const [countError, setCountError] = useState<string | undefined>();
  const [questions, setQuestions] = useState<QuestionResponse[]>([]);
  const [current, setCurrent] = useState(0);
  const [attempts, setAttempts] = useState<Record<number, AttemptResponse>>({});
  const [text, setText] = useState('');
  const [generating, setGenerating] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const { cooling, start } = useCooldown(15_000);

  const topicName = topics.find(([id]) => id === topicId)?.[1];
  const score = Object.values(attempts).filter((a) => a.is_correct).length;

  async function fetchQuestions(): Promise<QuestionResponse[] | null> {
    const n = Number(count);
    if (!Number.isInteger(n) || n < 1 || n > 10) {
      setCountError('Enter a whole number from 1 to 10.');
      return null;
    }
    setCountError(undefined);
    const generated = await generateQuestions(api, collectionId, { kind, count: n, topicId: topicId || undefined, documentId });
    let pool = generated.questions;
    // If generation did not produce enough questions, reuse existing ones for this PDF/topic/type.
    if (pool.length < n) {
      try {
        const existing = await listQuestions(api, collectionId, { limit: 100, offset: 0, documentId, topicId: topicId || undefined, kind });
        const have = new Set(pool.map((q) => q.id));
        pool = [...pool, ...shuffle(existing.items.filter((q) => !have.has(q.id)))].slice(0, n);
      } catch {
        /* keep generated questions */
      }
    }
    if (pool.length === 0) throw new Error('empty');
    return pool;
  }

  function begin(pool: QuestionResponse[]) {
    setQuestions(pool);
    setCurrent(0);
    setAttempts({});
    setText('');
    setPhase('quiz');
  }

  async function generate() {
    if (generating || cooling) return;
    setError('');
    setGenerating(true);
    try {
      const pool = await fetchQuestions();
      if (pool) begin(pool);
    } catch (e) {
      if (e instanceof Error && e.message === 'empty') setError('No questions are available yet. Try a different topic or type.');
      else setError(describeError(e));
      if (e instanceof ApiError && (e.code === 'llm_rate_limited' || e.code === 'rate_limited')) start();
    } finally {
      setGenerating(false);
    }
  }

  async function answer(input: { selectedIndex?: number; responseText?: string }) {
    const q = questions[current];
    if (!q || attempts[current] || submitting) return;
    setSubmitting(true);
    setError('');
    try {
      const attempt = await submitAttempt(api, q.id, input);
      setAttempts((p) => ({ ...p, [current]: attempt }));
      onAttemptSubmitted();
    } catch (e) {
      setError(describeError(e));
    } finally {
      setSubmitting(false);
    }
  }

  const next = () => {
    if (current < questions.length - 1) { setCurrent((p) => p + 1); setText(''); }
    else setPhase('results');
  };
  const resetToSetup = () => { setPhase('setup'); setQuestions([]); setAttempts({}); setCurrent(0); setError(''); };
  const trySame = () => { setCurrent(0); setAttempts({}); setText(''); setError(''); setPhase('quiz'); };

  const q = questions[current];
  const attempt = attempts[current];
  const card = 'bg-white dark:bg-surface-darkcard rounded-3xl p-6 md:p-8 shadow-neu dark:shadow-neu-dark';

  return (
    <AnimatePresence mode="wait">
      {phase === 'setup' && (
        <motion.div key="setup" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} className={card}>
          <div className="flex items-center gap-3 mb-6">
            <div className="w-12 h-12 rounded-2xl bg-brand-gradient flex items-center justify-center shadow-glow" aria-hidden="true"><BrainCircuit size={24} className="text-white" /></div>
            <div>
              <h2 className="font-display font-bold text-xl text-slate-800 dark:text-slate-100">Quiz Mode</h2>
              <p className="text-sm text-slate-400">Test your knowledge with AI-generated questions on this PDF</p>
            </div>
          </div>

          <form className="flex flex-col gap-5" onSubmit={(e) => { e.preventDefault(); void generate(); }} noValidate>
            <div className="grid sm:grid-cols-2 gap-4">
              <SelectField label="Type" value={kind} onChange={(e) => setKind(e.target.value as QuestionKind)} options={[{ value: 'mcq', label: 'Multiple choice' }, { value: 'short_answer', label: 'Short answer' }]} />
              <TextField label="How many (1–10)" type="number" inputMode="numeric" value={count} onChange={(e) => setCount(e.target.value)} error={countError} />
            </div>

            <div>
  <p className="text-sm font-display font-semibold text-slate-600 dark:text-slate-300 mb-2 flex items-center gap-2">
    <Tag size={13} className="text-brand-500" aria-hidden="true" />
    Focus Topic
    <span className="text-slate-400 font-normal">(optional)</span>
  </p>

  <div className="flex flex-wrap gap-2" role="group" aria-label="Focus topic">
    <button
      key="all"
      type="button"
      aria-pressed={!topicId}
      onClick={() => onTopicChange('')}
      className={`px-3 py-1.5 rounded-xl text-xs font-display font-semibold transition-all border-2 ${
        !topicId
          ? 'bg-brand-gradient text-white border-transparent shadow-glow'
          : 'bg-transparent border-slate-200 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:border-brand-400'
      }`}
    >
      All Topics
    </button>

    {topics.map(([id, name]) => (
      <button
        key={id}
        type="button"
        aria-pressed={topicId === id}
        onClick={() => onTopicChange(id)}
        className={`px-3 py-1.5 rounded-xl text-xs font-display font-semibold transition-all border-2 ${
          topicId === id
            ? 'bg-brand-gradient text-white border-transparent shadow-glow'
            : 'bg-transparent border-slate-200 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:border-brand-400'
        }`}
      >
        {name}
      </button>
    ))}
  </div>

  {topics.length === 0 && (
    <p className="text-xs text-slate-400 mt-2">
      No topics detected. Questions will be generated from the entire PDF.
    </p>
  )}
</div>

            {error && (
              <div role="alert" className="flex items-start gap-3 bg-red-50 dark:bg-red-500/10 border border-red-200 dark:border-red-500/30 rounded-2xl px-4 py-3">
                <AlertCircle size={16} className="text-red-500 flex-shrink-0 mt-0.5" aria-hidden="true" />
                <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
              </div>
            )}

            <Button type="submit" size="lg" loading={generating} disabled={generating || cooling} className="w-full">
              {generating ? 'Generating quiz… this can take a minute' : cooling ? 'Please wait a moment…' : <><Sparkles size={18} aria-hidden="true" />{topicName ? `Quiz on "${topicName}"` : 'Generate Quiz'}</>}
            </Button>
            <p className="text-xs text-slate-400 text-center">Your score counts toward Progress. Existing questions may be reused when new questions cannot be generated.</p>
          </form>
        </motion.div>
      )}

      {phase === 'quiz' && q && (
        <motion.div key={`q-${current}`} initial={{ opacity: 0, x: 40 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -40 }} transition={{ duration: 0.22 }}>
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <span className="text-sm font-display font-semibold text-slate-500 dark:text-slate-400">Question {current + 1} of {questions.length}</span>
              {topicName && <span className="text-xs bg-brand-500/10 text-brand-600 dark:text-brand-400 px-2 py-0.5 rounded-full font-display">{topicName}</span>}
            </div>
            <button type="button" onClick={resetToSetup} className="text-xs text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 transition-colors font-display">← Change settings</button>
          </div>

          <div className="flex gap-1.5 mb-4" role="img" aria-label={`Question ${current + 1} of ${questions.length}`}>
            {questions.map((_, i) => (
              <div key={i} className={`h-1.5 flex-1 rounded-full transition-all duration-300 ${i < current || (i === current && attempt) ? (attempts[i]?.is_correct ? 'bg-emerald-400' : 'bg-red-400') : i === current ? 'bg-brand-500' : 'bg-slate-200 dark:bg-slate-700'}`} />
            ))}
          </div>

          <div className={card}>
            <p className="font-display font-bold text-lg text-slate-800 dark:text-slate-100 mb-6 leading-relaxed break-words">{q.question}</p>

            {q.kind === 'mcq' ? (
              <div className="flex flex-col gap-3" role="group" aria-label="Answer choices">
                {(q.options ?? []).map((opt, i) => {
                  const isSelected = attempt?.selected_index === i;
                  const isCorrect = attempt?.correct_index === i;
                  const isWrong = !!attempt && isSelected && !isCorrect;
                  const showRight = !!attempt && isCorrect;
                  return (
                    <motion.button
                      key={i}
                      type="button"
                      disabled={!!attempt || submitting}
                      whileTap={!attempt ? { scale: 0.98 } : {}}
                      onClick={() => void answer({ selectedIndex: i })}
                      className={`w-full text-left px-5 py-4 rounded-2xl border-2 transition-all font-body text-sm ${
                        !attempt ? 'border-slate-200 dark:border-slate-600 hover:border-brand-400 hover:bg-brand-50 dark:hover:bg-brand-500/10 text-slate-700 dark:text-slate-200 cursor-pointer'
                        : showRight ? 'border-emerald-400 bg-emerald-50 dark:bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 cursor-default'
                        : isWrong ? 'border-red-400 bg-red-50 dark:bg-red-500/10 text-red-600 dark:text-red-400 cursor-default'
                        : 'border-slate-100 dark:border-slate-700 text-slate-400 opacity-50 cursor-default'
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <span className={`w-7 h-7 rounded-xl flex items-center justify-center text-xs font-bold flex-shrink-0 ${showRight ? 'bg-emerald-500 text-white' : isWrong ? 'bg-red-500 text-white' : 'bg-slate-100 dark:bg-slate-700 text-slate-500'}`} aria-hidden="true">
                          {showRight ? <CheckCircle size={14} /> : isWrong ? <XCircle size={14} /> : String.fromCharCode(65 + i)}
                        </span>
                        <span className="flex-1 break-words">{opt}</span>
                        {showRight && <span className="sr-only">Correct answer</span>}
                        {isWrong && <span className="sr-only">Your answer was incorrect</span>}
                      </div>
                    </motion.button>
                  );
                })}
              </div>
            ) : (
              <div className="flex flex-col gap-3">
                <TextField label="Your answer" multiline value={text} onChange={(e) => setText(e.target.value)} disabled={!!attempt || submitting} />
                {!attempt && <div><Button onClick={() => void answer({ responseText: text.trim() })} disabled={!text.trim() || submitting} loading={submitting}>Check answer</Button></div>}
              </div>
            )}

            {error && <p role="alert" className="mt-4 text-sm text-red-500">{error}</p>}

            {attempt && (
              <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="mt-5" aria-live="polite">
                <div className={`text-sm px-4 py-3 rounded-xl mb-4 ${attempt.is_correct ? 'bg-emerald-50 dark:bg-emerald-500/10 text-emerald-700 dark:text-emerald-400' : 'bg-amber-50 dark:bg-amber-500/10 text-amber-700 dark:text-amber-400'}`}>
                  <p>{attempt.is_correct ? '✅ Correct!' : `❌ The correct answer was: ${attempt.correct_answer}`}</p>
                  {attempt.kind === 'short_answer' && <p className="mt-1 text-xs opacity-80">Word-overlap score {Math.round(attempt.score * 100)}%. Short answers are graded by matching words; compare with the expected answer yourself.</p>}
                  <p className="mt-2 text-xs opacity-90"><strong>Explanation:</strong> {attempt.explanation}</p>
                  <p className="mt-1 text-xs opacity-80">Source: {attempt.source.document_filename}, page {attempt.source.page_number}</p>
                </div>
                <Button onClick={next} className="w-full">
                  {current < questions.length - 1 ? <><ChevronRight size={18} aria-hidden="true" /> Next Question</> : <><Trophy size={16} aria-hidden="true" /> See Results</>}
                </Button>
              </motion.div>
            )}
          </div>
        </motion.div>
      )}

      {phase === 'results' && (
        <motion.div key="results" initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} className={`${card} text-center`}>
          <div className="flex justify-center mb-4"><ScoreRing score={score} total={questions.length} /></div>
          <div className="w-12 h-12 rounded-2xl bg-brand-gradient flex items-center justify-center mx-auto mb-3 shadow-glow" aria-hidden="true"><Trophy size={24} className="text-white" /></div>
          <h2 className="font-display font-bold text-2xl text-slate-800 dark:text-slate-100 mb-1">
            {score === questions.length ? '🎉 Perfect Score!' : score >= questions.length / 2 ? '👍 Good Job!' : '💪 Keep Practicing!'}
          </h2>
          <p className="text-slate-500 dark:text-slate-400 mb-6">You got <span className="font-bold text-brand-500">{score}</span> out of <span className="font-bold">{questions.length}</span> correct</p>

          <ul className="text-left mb-6 space-y-2" aria-label="Question review">
            {questions.map((item, i) => {
              const a = attempts[i];
              const ok = !!a?.is_correct;
              return (
                <li key={item.id} className={`flex items-start gap-3 px-4 py-3 rounded-xl text-sm ${ok ? 'bg-emerald-50 dark:bg-emerald-500/10' : 'bg-red-50 dark:bg-red-500/10'}`}>
                  <span className="flex-shrink-0 mt-0.5">{ok ? <CheckCircle size={15} className="text-emerald-500" aria-hidden="true" /> : <XCircle size={15} className="text-red-500" aria-hidden="true" />}<span className="sr-only">{ok ? 'Correct' : 'Incorrect'}</span></span>
                  <div className="min-w-0">
                    <p className="font-display font-semibold text-slate-700 dark:text-slate-200 text-xs mb-0.5 break-words">Q{i + 1}: {item.question}</p>
                    {!ok && a && <p className="text-xs text-slate-500 dark:text-slate-400 break-words">✓ {a.correct_answer}</p>}
                  </div>
                </li>
              );
            })}
          </ul>

          {error && <p role="alert" className="mb-4 text-sm text-red-500 bg-red-50 dark:bg-red-500/10 px-4 py-2 rounded-xl">{error}</p>}

          <div className="flex gap-3 justify-center flex-wrap">
            <Button variant="secondary" onClick={trySame} icon={<RotateCcw size={15} aria-hidden="true" />}>Try Same Quiz</Button>
            <Button onClick={() => void generate()} loading={generating} disabled={generating || cooling} icon={<RefreshCw size={15} aria-hidden="true" />}>
              {generating ? 'Generating…' : cooling ? 'Please wait…' : 'New Questions'}
            </Button>
            <Button variant="ghost" onClick={resetToSetup}>Change Settings</Button>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
