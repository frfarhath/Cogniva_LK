//frontend/src/features/session/PracticeThread.tsx
import { useCallback, useState } from 'react';
import { getQuestionAnswer, listQuestions, submitAttempt } from '../../api/endpoints';
import { describeError } from '../../api/errors';
import type { AttemptResponse, QuestionAnswer, QuestionResponse } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { Button } from '../../components/ui/Button';
import { Notice } from '../../components/ui/Notice';
import { TextField } from '../../components/ui/TextField';
import { useResource } from '../../hooks/useResource';
import { formatPercent } from '../../lib/numbers';
import '../features.css';
import '../chat/chat.css';

export function AnswerFeedback({ result }: { result: AttemptResponse }) {
  const short = result.kind === 'short_answer';
  return (
    <div className="stack" aria-live="polite">
      <Notice kind={result.is_correct ? 'success' : 'error'}>
        {result.is_correct ? 'Correct.' : 'Not correct.'}
        {short ? ` Word-overlap score ${formatPercent(result.score)}.` : ''}
      </Notice>
      <p><strong>Correct answer:</strong> {result.correct_answer}</p>
      {short ? <p className="muted">Short answers are graded by matching words; compare with the expected answer yourself.</p> : null}
      <p><strong>Explanation:</strong> {result.explanation}</p>
      <details>
        <summary>Source: {result.source.document_filename}, page {result.source.page_number}</summary>
        <p className="passage__text">{result.source.excerpt}</p>
      </details>
    </div>
  );
}

function Turn({ question }: { question: QuestionResponse }) {
  const api = useApi();
  const [selected, setSelected] = useState<number | null>(null);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AttemptResponse | null>(null);
  const [revealed, setRevealed] = useState<QuestionAnswer | null>(null);
  const mcq = question.kind === 'mcq';
  const canCheck = mcq ? selected !== null : text.trim().length > 0;

  async function run(fn: () => Promise<void>) {
    setBusy(true); setError(null);
    try { await fn(); } catch (e) { setError(describeError(e)); } finally { setBusy(false); }
  }
  const check = () => run(async () =>
    setResult(await submitAttempt(api, question.id, mcq ? { selectedIndex: selected ?? undefined } : { responseText: text.trim() })));
  const reveal = () => run(async () => setRevealed(await getQuestionAnswer(api, question.id)));

  return (
    <>
      <article className="chat__msg chat__msg--user">
        <div className="chat__meta"><strong>Practice question</strong><span className="muted">page {question.source.page_number}</span></div>
        {mcq ? (
          <fieldset className="options" disabled={busy || result !== null}>
            <legend><strong>{question.question}</strong></legend>
            {(question.options ?? []).map((option, i) => {
              const state = result ? (i === result.correct_index ? ' option--correct' : i === result.selected_index ? ' option--wrong' : '') : '';
              return (
                <label key={i} className={`option${state}`}>
                  <input type="radio" name={`q-${question.id}`} checked={selected === i} onChange={() => setSelected(i)} />
                  <span>{option}</span>
                </label>
              );
            })}
          </fieldset>
        ) : (
          <>
            <p><strong>{question.question}</strong></p>
            <TextField label="Your answer" multiline value={text} onChange={(e) => setText(e.target.value)} disabled={busy || result !== null} />
          </>
        )}
        {error ? <Notice kind="error">{error}</Notice> : null}
        {!result ? (
          <div className="row">
            <Button variant="primary" onClick={() => void check()} disabled={busy || !canCheck}>Check my answer</Button>
            {!revealed ? <Button onClick={() => void reveal()} disabled={busy}>Show answer</Button> : null}
          </div>
        ) : null}
      </article>

      {result ? (
        <article className="chat__msg chat__msg--assistant"><AnswerFeedback result={result} /></article>
      ) : revealed ? (
        <article className="chat__msg chat__msg--assistant">
          <p><strong>Answer:</strong> {revealed.answer}</p>
          <p><strong>Explanation:</strong> {revealed.explanation}</p>
        </article>
      ) : null}
    </>
  );
}

export function PracticeThread({ collectionId, documentId, version }: { collectionId: string; documentId: string; version: number }) {
  const api = useApi();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const load = useCallback((s: AbortSignal) => listQuestions(api, collectionId, { limit: 50, offset: 0, documentId }, s), [api, collectionId, documentId, version]);
  const { state } = useResource(load);
  if (state.status !== 'success' || state.data.items.length === 0) return null;
  const ordered = [...state.data.items].reverse(); // API is newest-first; chat reads oldest-first
  return (
    <>
      <div id="practice-anchor" className="chat__meta muted">— Practice questions —</div>
      {ordered.map((q) => <Turn key={q.id} question={q} />)}
    </>
  );
}