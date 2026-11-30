//frontend/src/features/charts/ProgressCharts.tsx
import type { CoverageStatus, DailyProgress, TopicCoverage } from '../../api/types';
import { formatPercent } from '../../lib/numbers';

export const STATUS_STYLE: Record<CoverageStatus, { label: string; chip: string; bar: string }> = {
  mastered: { label: 'Mastered', chip: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-400', bar: 'bg-emerald-400' },
  on_track: { label: 'On track', chip: 'bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-400', bar: 'bg-brand-500' },
  needs_review: { label: 'Needs review', chip: 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-400', bar: 'bg-amber-400' },
  not_started: { label: 'Not started', chip: 'bg-slate-100 text-slate-500 dark:bg-slate-700 dark:text-slate-300', bar: 'bg-slate-300 dark:bg-slate-600' },
};

export function AccuracyRing({ correct, attempts }: { correct: number; attempts: number }) {
  const ratio = attempts ? correct / attempts : 0;
  const r = 40;
  const circ = 2 * Math.PI * r;
  return (
    <div className="relative w-32 h-32 flex-shrink-0" role="img" aria-label={`Accuracy ${formatPercent(ratio)}: ${correct} of ${attempts} correct`}>
      <svg viewBox="0 0 96 96" className="absolute inset-0 -rotate-90" aria-hidden="true">
        <circle cx="48" cy="48" r={r} fill="none" strokeWidth="8" className={attempts ? 'stroke-red-300 dark:stroke-red-500/40' : 'stroke-slate-200 dark:stroke-slate-700'} />
        <circle cx="48" cy="48" r={r} fill="none" strokeWidth="8" strokeLinecap="round" className="stroke-emerald-500 transition-all duration-700" strokeDasharray={circ} strokeDashoffset={circ * (1 - ratio)} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-display font-bold text-2xl text-slate-800 dark:text-slate-100">{formatPercent(ratio)}</span>
        <span className="text-xs text-slate-400">{correct}/{attempts} correct</span>
      </div>
    </div>
  );
}

const BASE = 140;
const MAX_BAR = 120;

export function ActivityChart({ daily }: { daily: DailyProgress[] }) {
  const max = Math.max(1, ...daily.map((d) => d.attempts));
  const total = daily.reduce((sum, d) => sum + d.attempts, 0);
  return (
    <div>
      <svg viewBox="0 0 560 168" className="w-full h-auto" role="img" aria-label={`Quiz attempts per day over the last ${daily.length} days: ${total} in total`}>
        <line x1="0" x2="560" y1={BASE} y2={BASE} className="stroke-slate-200 dark:stroke-slate-700" strokeWidth="1" />
        {daily.map((d, i) => {
          const x = i * 40 + 6;
          const h = (d.attempts / max) * MAX_BAR;
          const hc = (d.correct / max) * MAX_BAR;
          return (
            <g key={d.date}>
              <title>{`${d.date}: ${d.correct} of ${d.attempts} correct`}</title>
              {d.attempts === 0 ? (
                <rect x={x} y={BASE - 2} width="28" height="2" rx="1" className="fill-slate-200 dark:fill-slate-700" />
              ) : (
                <>
                  <rect x={x} y={BASE - h} width="28" height={Math.max(0, h - hc)} rx="3" className="fill-red-400" />
                  <rect x={x} y={BASE - hc} width="28" height={hc} rx="3" className="fill-emerald-400" />
                </>
              )}
              <text x={x + 14} y="158" textAnchor="middle" className="fill-slate-400 text-[9px]">{d.date.slice(8)}</text>
            </g>
          );
        })}
      </svg>
      <p className="flex items-center gap-4 text-xs text-slate-400 mt-1">
        <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm bg-emerald-400" aria-hidden="true" /> Correct</span>
        <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm bg-red-400" aria-hidden="true" /> Incorrect</span>
      </p>
    </div>
  );
}

export function TopicPerformance({ topics, emptyMessage }: { topics: TopicCoverage[]; emptyMessage?: string }) {
  if (topics.length === 0) {
    return <p className="text-sm text-slate-400">{emptyMessage ?? 'No topics were detected in this PDF, so progress is tracked for the whole document.'}</p>;
  }
  return (
    <ul className="flex flex-col gap-3" aria-label="Topic performance">
      {topics.map((t) => {
        const style = STATUS_STYLE[t.status];
        return (
          <li key={t.topic_id ?? 'whole'} className="rounded-2xl bg-white dark:bg-surface-darkcard shadow-neu dark:shadow-neu-dark border border-white/60 dark:border-slate-700/40 px-4 py-3">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <p className="font-display font-semibold text-sm text-slate-800 dark:text-slate-100 break-words min-w-0">
                {t.topic_name}
                {t.start_page ? <span className="ml-2 text-xs font-normal text-slate-400">pages {t.start_page}–{t.end_page}</span> : null}
              </p>
              <span className={`text-xs px-2.5 py-0.5 rounded-full font-display font-semibold ${style.chip}`}>{style.label}</span>
            </div>
            <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-700 overflow-hidden" role="img" aria-label={`Accuracy ${formatPercent(t.accuracy)}`}>
              <div className={`h-full ${style.bar} transition-all duration-500`} style={{ width: formatPercent(t.accuracy) }} />
            </div>
            <p className="text-xs text-slate-400 mt-1.5">
              {t.attempts === 0 ? 'No attempts yet' : `${t.correct}/${t.attempts} correct (${formatPercent(t.accuracy)})`} · {t.questions_attempted}/{t.questions_total} questions tried
            </p>
          </li>
        );
      })}
    </ul>
  );
}