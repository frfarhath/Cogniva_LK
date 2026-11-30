// frontend/src/features/session/SessionProgress.tsx
import { BrainCircuit, CheckCircle2, FileText, Flame, HelpCircle, Layers, ListChecks, MessageSquare, PenLine, Target, TrendingUp } from 'lucide-react';
import { useCallback, useState } from 'react';
import { getDocumentInsights, getDocumentProgress, getDocumentStats } from '../../api/endpoints';
import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { Notice } from '../../components/ui/Notice';
import { SearchField } from '../../components/ui/SearchField';
import { StatCard } from '../../components/ui/StatCard';
import { useResource } from '../../hooks/useResource';
import { formatPercent } from '../../lib/numbers';
import { AccuracyRing, ActivityChart, TopicPerformance } from '../charts/ProgressCharts';

const panel = 'bg-white dark:bg-surface-darkcard rounded-2xl p-5 shadow-neu dark:shadow-neu-dark border border-white/60 dark:border-slate-700/40';
const h2 = 'font-display font-bold text-lg text-slate-800 dark:text-slate-100 mb-4 flex items-center gap-2';

export function SessionProgress({ documentId, refreshKey }: { documentId: string; refreshKey: number }) {
  const api = useApi();
  const loadStats = useCallback((signal: AbortSignal) => getDocumentStats(api, documentId, signal), [api, documentId]);
  const loadProgress = useCallback((signal: AbortSignal) => getDocumentProgress(api, documentId, signal), [api, documentId]);
  const loadInsights = useCallback((signal: AbortSignal) => getDocumentInsights(api, documentId, signal), [api, documentId]);
  const stats = useResource(loadStats, { refreshKey });
  const progress = useResource(loadProgress, { refreshKey });
  const insights = useResource(loadInsights, { refreshKey });
  const [topicQuery, setTopicQuery] = useState('');

  return (
    <div className="flex flex-col gap-8">
      <section aria-labelledby="stats-h">
        <h2 id="stats-h" className={h2}><FileText size={18} className="text-brand-500" aria-hidden="true" /> Document statistics</h2>
        <ResourceBody state={stats.state} reload={stats.reload}>
          {(s) => (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4">
              <StatCard icon={FileText} label="Pages" value={s.page_count ?? 'Not available'} delay={0.05} />
              <StatCard icon={MessageSquare} label="Chat questions asked" value={s.messages} color="bg-gradient-to-br from-emerald-400 to-teal-500" delay={0.1} />
              <StatCard icon={HelpCircle} label="Total quiz questions" value={s.questions_total} color="bg-gradient-to-br from-violet-400 to-purple-500" delay={0.15} />
              <StatCard icon={ListChecks} label="Multiple-choice questions" value={s.mcq_questions} color="bg-gradient-to-br from-amber-400 to-orange-500" delay={0.2} />
              <StatCard icon={PenLine} label="Short-answer questions" value={s.short_answer_questions} delay={0.25} />
              <StatCard icon={BrainCircuit} label="Quiz attempts" value={s.attempts} color="bg-gradient-to-br from-emerald-400 to-teal-500" delay={0.3} />
              <StatCard icon={Target} label="Questions attempted" value={s.questions_attempted} color="bg-gradient-to-br from-violet-400 to-purple-500" delay={0.35} />
              <StatCard icon={CheckCircle2} label="Correct answers" value={s.correct} color="bg-gradient-to-br from-amber-400 to-orange-500" delay={0.4} />
            </div>
          )}
        </ResourceBody>
      </section>

      <section aria-labelledby="progress-h">
        <h2 id="progress-h" className={h2}><TrendingUp size={18} className="text-brand-500" aria-hidden="true" /> Quiz progress</h2>
        <ResourceBody state={progress.state} reload={progress.reload}>
          {(p) => (
            <div className="grid lg:grid-cols-[auto_1fr] gap-4">
              <div className={`${panel} flex flex-col items-center gap-3`}>
                <AccuracyRing correct={p.correct} attempts={p.attempts} />
                <p className="text-xs text-slate-400 text-center">
                  {p.questions_attempted} of {p.questions_total} questions attempted
                </p>
              </div>
              <ResourceBody state={insights.state} reload={insights.reload}>
                {(i) => (
                  <div className={panel}>
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                      <h3 className="font-display font-semibold text-slate-700 dark:text-slate-200">Activity, last {i.daily.length} days</h3>
                      <span className="flex items-center gap-1.5 text-xs font-display font-semibold text-amber-600 dark:text-amber-400">
                        <Flame size={14} aria-hidden="true" /> {i.current_streak_days}-day streak
                      </span>
                    </div>
                    <ActivityChart daily={i.daily} />
                  </div>
                )}
              </ResourceBody>
            </div>
          )}
        </ResourceBody>
      </section>

      <section aria-labelledby="topics-h">
        <h2 id="topics-h" className={h2}><Layers size={18} className="text-brand-500" aria-hidden="true" /> Topics covered</h2>
        <ResourceBody state={insights.state} reload={insights.reload}>
          {(i) => {
            const review = i.topics.filter((t) => t.status === 'needs_review');
            const ratio = i.topics_total ? i.topics_covered / i.topics_total : 0;
            return (
              <div className="flex flex-col gap-4">
                {i.topics_total > 0 ? (
                  <div className={panel}>
                    <div className="flex justify-between text-sm mb-2">
                      <span className="font-display font-semibold text-slate-700 dark:text-slate-200">{i.topics_covered} of {i.topics_total} topics practised</span>
                      <span className="text-slate-400">{formatPercent(ratio)}</span>
                    </div>
                    <div className="h-2.5 rounded-full bg-slate-100 dark:bg-slate-700 overflow-hidden" role="img" aria-label={`${i.topics_covered} of ${i.topics_total} topics practised`}>
                      <div className="h-full bg-brand-gradient transition-all duration-500" style={{ width: formatPercent(ratio) }} />
                    </div>
                  </div>
                ) : null}
                {review.length > 0 ? <Notice kind="warning">Focus next on: {review.map((t) => t.topic_name).join(', ')}.</Notice> : null}
                {i.topics.length > 0 ? (
                  <SearchField label="Search topics" placeholder="Search topics…" value={topicQuery} onChange={setTopicQuery} />
                ) : null}
                <TopicPerformance
                  topics={i.topics.filter((t) => t.topic_name.toLowerCase().includes(topicQuery.trim().toLowerCase()))}
                  emptyMessage={topicQuery.trim() ? `No topics match “${topicQuery.trim()}”.` : undefined}
                />
              </div>
            );
          }}
        </ResourceBody>
      </section>
    </div>
  );
}