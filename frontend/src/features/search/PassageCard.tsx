import { formatScore } from '../../lib/numbers';
import '../features.css';

interface Props {
  id?: string;
  label?: string;
  filename: string;
  page: number;
  score?: number | null;
  content: string;
  active?: boolean;
}

/** Model- and document-derived text is rendered as plain text only. */
export function PassageCard({ id, label, filename, page, score, content, active }: Props) {
  return (
    <li id={id} tabIndex={-1} className={`passage${active ? ' passage--active' : ''}`} aria-current={active ? 'true' : undefined}>
      <div className="passage__meta">
        {label ? <span className="badge badge--info">{label}</span> : null}
        <span>{filename}</span>
        <span className="muted">page {page}</span>
        {score != null ? <span className="muted">score {formatScore(score)}</span> : null}
      </div>
      <p className="passage__text">{content}</p>
    </li>
  );
}
