
// frontend/src/features/session/SessionProgress.tsx
import { useCallback } from 'react';

import {
  getDocumentProgress,
  getDocumentStats,
} from '../../api/endpoints';

import type {
  DocumentStats,
  ProgressResponse,
} from '../../api/types';

import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { Card } from '../../components/ui/Card';
import { useResource } from '../../hooks/useResource';
import { formatPercent } from '../../lib/numbers';

import '../features.css';

interface SessionProgressProps {
  documentId: string;
  refreshKey: number;
}

function Stat({
  label,
  value,
}: {
  label: string;
  value: string | number;
}) {
  return (
    <div className="stat" key={label}>
      <dt className="muted">{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

function StatisticsContent({ stats }: { stats: DocumentStats }) {
  return (
    <dl className="stats">
      <Stat
        label="Pages"
        value={stats.page_count ?? 'Not available'}
      />
      <Stat
        label="Chat questions asked"
        value={stats.messages}
      />
      <Stat
        label="Total quiz questions"
        value={stats.questions_total}
      />
      <Stat
        label="Multiple-choice questions"
        value={stats.mcq_questions}
      />
      <Stat
        label="Short-answer questions"
        value={stats.short_answer_questions}
      />
      <Stat
        label="Quiz attempts"
        value={stats.attempts}
      />
      <Stat
        label="Questions attempted"
        value={stats.questions_attempted}
      />
      <Stat
        label="Correct answers"
        value={stats.correct}
      />
      <Stat
        label="Accuracy"
        value={formatPercent(stats.accuracy)}
      />
    </dl>
  );
}

function ProgressContent({
  progress,
}: {
  progress: ProgressResponse;
}) {
  return (
    <div className="stack">
      <dl className="stats">
        <Stat label="Attempts" value={progress.attempts} />
        <Stat label="Correct answers" value={progress.correct} />
        <Stat
          label="Questions attempted"
          value={progress.questions_attempted}
        />
        <Stat
          label="Total questions"
          value={progress.questions_total}
        />
        <Stat
          label="Overall accuracy"
          value={formatPercent(progress.accuracy)}
        />
      </dl>

      <h3>Progress by topic</h3>

      {progress.topics.length === 0 ? (
        <p className="muted">
          No quiz attempts have been recorded yet.
        </p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Topic</th>
                <th scope="col">Attempts</th>
                <th scope="col">Correct</th>
                <th scope="col">Accuracy</th>
              </tr>
            </thead>

            <tbody>
              {progress.topics.map((topic) => (
                <tr key={topic.topic_id ?? 'untopiced'}>
                  <td>{topic.topic_name ?? 'Untopiced'}</td>
                  <td>{topic.attempts}</td>
                  <td>{topic.correct}</td>
                  <td>{formatPercent(topic.accuracy)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function SessionProgress({
  documentId,
  refreshKey,
}: SessionProgressProps) {
  const api = useApi();

  const loadStats = useCallback(
    (signal: AbortSignal) =>
      getDocumentStats(api, documentId, signal),
    [api, documentId],
  );

  const loadProgress = useCallback(
    (signal: AbortSignal) =>
      getDocumentProgress(api, documentId, signal),
    [api, documentId],
  );

  const statsResource = useResource(loadStats, { refreshKey });
  const progressResource = useResource(loadProgress, { refreshKey });

  return (
    <div className="stack">
      <Card title="Document statistics">
        <ResourceBody
          state={statsResource.state}
          reload={statsResource.reload}
        >
          {(stats) => <StatisticsContent stats={stats} />}
        </ResourceBody>
      </Card>

      <Card title="Quiz progress">
        <ResourceBody
          state={progressResource.state}
          reload={progressResource.reload}
        >
          {(progress) => (
            <ProgressContent progress={progress} />
          )}
        </ResourceBody>
      </Card>
    </div>
  );
}
