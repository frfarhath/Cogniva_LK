
import { useState, type FormEvent } from 'react';

import {
  generateQuestions,
  listQuestions,
  submitAttempt,
} from '../../api/endpoints';

import { ApiError, describeError } from '../../api/errors';
import type {
  AttemptResponse,
  QuestionKind,
  QuestionResponse,
} from '../../api/types';

import { useApi } from '../../auth/ApiProvider';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Notice } from '../../components/ui/Notice';
import { SelectField } from '../../components/ui/SelectField';
import { TextField } from '../../components/ui/TextField';
import { useCooldown } from '../../hooks/useCooldown';
import { formatPercent } from '../../lib/numbers';
import { AnswerFeedback } from './PracticeThread';

import '../features.css';

function shuffleQuestions(questions: QuestionResponse[]): QuestionResponse[] {
  const shuffled = [...questions];

  for (let i = shuffled.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [shuffled[i], shuffled[j]] = [shuffled[j]!, shuffled[i]!];
  }

  return shuffled;
}

function QuizQuestion({
  question,
  number,
  total,
  onAttemptSubmitted,
  onNext,
}: {
  question: QuestionResponse;
  number: number;
  total: number;
  onAttemptSubmitted: () => void;
  onNext: (correct: boolean) => void;
}) {
  const api = useApi();
  const mcq = question.kind === 'mcq';

  const [selected, setSelected] = useState<number | null>(null);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AttemptResponse | null>(null);

  async function check() {
    setBusy(true);
    setError(null);

    try {
      const attempt = await submitAttempt(
        api,
        question.id,
        mcq
          ? { selectedIndex: selected ?? undefined }
          : { responseText: text.trim() },
      );

      setResult(attempt);
      onAttemptSubmitted();
    } catch (e) {
      setError(describeError(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title={`Question ${number} of ${total}`}>
      <div className="stack">
        {mcq ? (
          <fieldset className="options" disabled={busy || result !== null}>
            <legend>
              <strong>{question.question}</strong>
            </legend>

            {(question.options ?? []).map((option, i) => {
              const state = result
                ? i === result.correct_index
                  ? ' option--correct'
                  : i === result.selected_index
                    ? ' option--wrong'
                    : ''
                : '';

              return (
                <label key={i} className={`option${state}`}>
                  <input
                    type="radio"
                    name={`quiz-${question.id}`}
                    checked={selected === i}
                    onChange={() => setSelected(i)}
                  />
                  <span>{option}</span>
                </label>
              );
            })}
          </fieldset>
        ) : (
          <>
            <p>
              <strong>{question.question}</strong>
            </p>

            <TextField
              label="Your answer"
              multiline
              value={text}
              onChange={(e) => setText(e.target.value)}
              disabled={busy || result !== null}
            />
          </>
        )}

        {error ? <Notice kind="error">{error}</Notice> : null}

        {result ? <AnswerFeedback result={result} /> : null}

        <div>
          {result ? (
            <Button
              variant="primary"
              onClick={() => onNext(result.is_correct)}
            >
              {number === total ? 'Finish' : 'Next question'}
            </Button>
          ) : (
            <Button
              variant="primary"
              onClick={() => void check()}
              disabled={
                busy || (mcq ? selected === null : !text.trim())
              }
            >
              {busy ? 'Checking…' : 'Check answer'}
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}

export function QuizTab({
  collectionId,
  documentId,
  topicId,
  onAttemptSubmitted,
}: {
  collectionId: string;
  documentId: string;
  topicId: string;
  onAttemptSubmitted: () => void;
}) {
  const api = useApi();

  const [kind, setKind] = useState<QuestionKind>('mcq');
  const [count, setCount] = useState('5');
  const [countError, setCountError] = useState<string | undefined>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [questions, setQuestions] = useState<QuestionResponse[] | null>(null);
  const [index, setIndex] = useState(0);
  const [correct, setCorrect] = useState(0);
  const [done, setDone] = useState(false);

  const { cooling, start } = useCooldown(15_000);

  async function begin(event: FormEvent) {
    event.preventDefault();

    if (busy || cooling) return;

    const n = Number(count);

    if (!Number.isInteger(n) || n < 1 || n > 10) {
      setCountError('Enter a whole number from 1 to 10.');
      return;
    }

    setCountError(undefined);
    setBusy(true);
    setError(null);

    try {
      const generated = await generateQuestions(api, collectionId, {
        kind,
        count: n,
        topicId: topicId || undefined,
        documentId,
      });

      let pool = generated.questions;

      // If generation did not produce enough questions, reuse existing
      // questions belonging to this PDF and the selected topic/type.
      if (pool.length < n) {
        try {
          const existing = await listQuestions(api, collectionId, {
            limit: 100,
            offset: 0,
            documentId,
            topicId: topicId || undefined,
            kind,
          });

          const have = new Set(pool.map((question) => question.id));

          const extra = shuffleQuestions(
            existing.items.filter((question) => !have.has(question.id)),
          );

          pool = [...pool, ...extra].slice(0, n);
        } catch {
          // Keep any successfully generated questions if loading the
          // existing question pool fails.
        }
      }

      if (pool.length === 0) {
        setError('No questions are available yet. Try another topic or type.');
      } else {
        setQuestions(pool);
        setIndex(0);
        setCorrect(0);
        setDone(false);
      }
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

  if (questions && done) {
    return (
      <Card title="Quiz finished">
        <div className="stack">
          <p>
            <strong>
              {correct} / {questions.length}
            </strong>{' '}
            correct ({formatPercent(correct / questions.length)}).
          </p>

          <div
            className="bar"
            role="img"
            aria-label={`Score ${formatPercent(correct / questions.length)}`}
          >
            <div
              className="bar__fill"
              style={{
                width: formatPercent(correct / questions.length),
              }}
            />
          </div>

          <div>
            <Button
              variant="primary"
              onClick={() => {
                setQuestions(null);
                setDone(false);
              }}
            >
              New quiz
            </Button>
          </div>
        </div>
      </Card>
    );
  }

  if (questions) {
    return (
      <QuizQuestion
        key={questions[index]!.id}
        question={questions[index]!}
        number={index + 1}
        total={questions.length}
        onAttemptSubmitted={onAttemptSubmitted}
        onNext={(isCorrect) => {
          setCorrect((current) => current + (isCorrect ? 1 : 0));

          if (index + 1 >= questions.length) {
            setDone(true);
          } else {
            setIndex(index + 1);
          }
        }}
      />
    );
  }

  return (
    <Card title="Quiz on this PDF">
      <form className="form" onSubmit={(e) => void begin(e)} noValidate>
        <div className="inline-form">
          <SelectField
            label="Type"
            value={kind}
            onChange={(e) => setKind(e.target.value as QuestionKind)}
            options={[
              { value: 'mcq', label: 'Multiple choice' },
              { value: 'short_answer', label: 'Short answer' },
            ]}
          />

          <TextField
            label="How many (1–10)"
            type="number"
            inputMode="numeric"
            value={count}
            onChange={(e) => setCount(e.target.value)}
            error={countError}
          />
        </div>

        <p className="muted">
          Uses the topic selected above (or the whole PDF). Your score counts
          toward Progress. Existing questions may be reused when new questions
          cannot be generated.
        </p>

        {error ? <Notice kind="error">{error}</Notice> : null}

        <div>
          <Button
            type="submit"
            variant="primary"
            disabled={busy || cooling}
          >
            {busy
              ? 'Generating… this can take a minute'
              : cooling
                ? 'Please wait a moment…'
                : 'Start quiz'}
          </Button>
        </div>
      </form>
    </Card>
  );
}
