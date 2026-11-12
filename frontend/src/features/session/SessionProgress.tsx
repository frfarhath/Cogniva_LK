// frontend/src/features/session/SessionProgress.tsx
import { BrainCircuit, CheckCircle2, FileText, HelpCircle, ListChecks, MessageSquare, PenLine, Target, TrendingUp } from 'lucide-react';
import { useCallback } from 'react';
import { getDocumentProgress, getDocumentStats } from '../../api/endpoints';
import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { StatCard } from '../../components/ui/StatCard';
import { useResource } from '../../hooks/useResource';
import { formatPercent } from '../../lib/numbers';

export function SessionProgress({ documentId, refreshKey }: { documentId: string; refreshKey: number }) {
  const api = useApi();
  const loadStats = useCallback((signal: AbortSignal) => getDocumentStats(api, documentId, signal), [api, documentId]);
  const loadProgress = useCallback((signal: AbortSignal) => getDocumentProgress(api, documentId, signal), [api, documentId]);
  const stats = useResource(loadStats, { refreshKey });
  const progress = useResource(loadProgress, { refreshKey });

  return (
    <div className="flex flex-col gap-8">
      <section aria-labelledby="stats-h">
        <h2 id="stats-h" className="font-display font-bold text-lg text-slate-800 dark:text-slate-100 mb-4 flex items-center gap-2"><FileText size={18} className="text-brand-500" aria-hidden="true" /> Document statistics</h2>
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
        <h2 id="progress-h" className="font-display font-bold text-lg text-slate-800 dark:text-slate-100 mb-4 flex items-center gap-2"><TrendingUp size={18} className="text-brand-500" aria-hidden="true" /> Quiz progress</h2>
        <ResourceBody state={progress.state} reload={progress.reload}>
          {(p) => (
            <div className="flex flex-col gap-5">
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4">
                <StatCard icon={BrainCircuit} label="Attempts" value={p.attempts} />
                <StatCard icon={CheckCircle2} label="Correct answers" value={p.correct} color="bg-gradient-to-br from-emerald-400 to-teal-500" delay={0.05} />
                <StatCard icon={Target} label="Questions attempted" value={`${p.questions_attempted} / ${p.questions_total}`} color="bg-gradient-to-br from-violet-400 to-purple-500" delay={0.1} />
                <StatCard icon={TrendingUp} label="Overall accuracy" value={formatPercent(p.accuracy)} color="bg-gradient-to-br from-amber-400 to-orange-500" delay={0.15} />
              </div>

              <h3 className="font-display font-semibold text-slate-700 dark:text-slate-200">Progress by topic</h3>
              {p.topics.length === 0 ? (
                <p className="text-sm text-slate-400">No quiz attempts have been recorded yet.</p>
              ) : (
                <div className="overflow-x-auto rounded-2xl bg-white dark:bg-surface-darkcard shadow-neu dark:shadow-neu-dark border border-white/60 dark:border-slate-700/40">
                  <table className="w-full text-sm font-body">
                    <thead>
                      <tr className="text-left text-slate-500 dark:text-slate-400 border-b border-slate-100 dark:border-slate-700">
                        <th scope="col" className="px-5 py-3 font-display font-semibold">Topic</th>
                        <th scope="col" className="px-5 py-3 font-display font-semibold">Attempts</th>
                        <th scope="col" className="px-5 py-3 font-display font-semibold">Correct</th>
                        <th scope="col" className="px-5 py-3 font-display font-semibold">Accuracy</th>
                      </tr>
                    </thead>
                    <tbody>
                      {p.topics.map((t) => (
                        <tr key={t.topic_id ?? 'untopiced'} className="border-b last:border-0 border-slate-100 dark:border-slate-700/60 text-slate-700 dark:text-slate-200">
                          <td className="px-5 py-3">{t.topic_name ?? 'Untopiced'}</td>
                          <td className="px-5 py-3">{t.attempts}</td>
                          <td className="px-5 py-3">{t.correct}</td>
                          <td className="px-5 py-3">
                            <div className="flex items-center gap-3">
                              <div className="h-2 w-24 rounded-full bg-slate-100 dark:bg-slate-700 overflow-hidden" aria-hidden="true"><div className="h-full bg-brand-gradient" style={{ width: formatPercent(t.accuracy) }} /></div>
                              <span>{formatPercent(t.accuracy)}</span>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </ResourceBody>
      </section>
    </div>
  );
}
