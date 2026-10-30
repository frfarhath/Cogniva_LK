//frontend/src/components/ui/Card.tsx
import type { ReactNode } from 'react';
import './ui.css';

export function Card({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <section className="card">
      {title ? <h2 className="card__title">{title}</h2> : null}
      {children}
    </section>
  );
}
