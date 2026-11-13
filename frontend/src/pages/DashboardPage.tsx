//frontend/src/pages/DashboardPage.tsx
import { useUser } from '@clerk/clerk-react';
import { motion } from 'framer-motion';
import { BookOpen, FolderOpen, FolderPlus, Library, ServerCog, ShieldCheck, Trash2, Search, Clock } from 'lucide-react';
import { useCallback, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { deleteCollection, getMe, getReadiness } from '../api/endpoints';
import { describeError } from '../api/errors';
import type { Collection } from '../api/types';
import { useApi } from '../auth/ApiProvider';
import { Button } from '../components/ui/Button';
import { ConfirmDialog } from '../components/ui/ConfirmDialog';
import { Notice, type NoticeKind } from '../components/ui/Notice';
import { Pagination } from '../components/ui/Pagination';
import { SearchField } from '../components/ui/SearchField';
import { StatCard } from '../components/ui/StatCard';
import { COLLECTION_PAGE_SIZE } from '../config/limits';
import { useCollections } from '../features/collections/CollectionsContext';
import { useResource } from '../hooks/useResource';

export function DashboardPage() {
  const api = useApi();
  const { user } = useUser();
  const { collections, reload, bump, openCreate } = useCollections();
  const name = user?.firstName ?? user?.username ?? '';

  const loadMe = useCallback((s: AbortSignal) => getMe(api, s), [api]);
  const loadReady = useCallback((s: AbortSignal) => getReadiness(api, s), [api]);
  const me = useResource(loadMe);
  const ready = useResource(loadReady);

  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const [pendingDelete, setPendingDelete] = useState<Collection | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [message, setMessage] = useState<{ kind: NoticeKind; text: string } | null>(null);

  const all = useMemo(() => (collections.status === 'success' ? collections.data : []), [collections]);
  const needle = query.trim().toLowerCase();
  const filtered = useMemo(
    () => (needle ? all.filter((c) => `${c.name} ${c.description ?? ''}`.toLowerCase().includes(needle)) : all),
    [all, needle],
  );
  const safeOffset = offset >= filtered.length ? 0 : offset;
  const pageItems = filtered.slice(safeOffset, safeOffset + COLLECTION_PAGE_SIZE);
  const totalDocs = all.reduce((sum, c) => sum + c.document_count, 0);

  async function confirmDelete() {
    if (!pendingDelete) return;
    setDeleting(true);
    try {
      await deleteCollection(api, pendingDelete.id);
      setMessage({ kind: 'success', text: `Collection “${pendingDelete.name}” was deleted.` });
      bump();
    } catch (e) {
      setMessage({ kind: 'error', text: describeError(e) });
    } finally {
      setDeleting(false);
      setPendingDelete(null);
    }
  }

 const actions = [
  {
    icon: FolderPlus,
    label: 'Create a Collection',
    sub: 'Organise a subject or course',
    gradient: 'from-blue-500 to-indigo-500',
    onClick: openCreate
  },
  {
    icon: Search,
    label: 'Search Documents',
    sub: 'Find study materials and textbooks',
    gradient: 'from-violet-500 to-purple-500',
    href: '#collections' 
  },
  {
    icon: Library,
    label: 'Official E-Books',
    sub: 'Free government textbooks',
    gradient: 'from-emerald-500 to-teal-500',
    to: '/ebooks'
  },
];
  return (
    <div className="max-w-6xl mx-auto">
      <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="mb-8">
        <h1 className="font-display font-bold text-2xl md:text-3xl text-slate-800 dark:text-slate-100">
          Good day{name ? ', ' : ''}{name ? <span className="gradient-text">{name}</span> : null} 👋
        </h1>
        <p className="text-slate-500 dark:text-slate-400 mt-1">Ready to continue learning?</p>
      </motion.div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4 mb-8">
        <StatCard icon={FolderOpen} label="Collections" value={collections.status === 'success' ? all.length : '…'} delay={0.1} />
        <StatCard icon={BookOpen} label="Documents" value={collections.status === 'success' ? totalDocs : '…'} color="bg-gradient-to-br from-emerald-400 to-teal-500" delay={0.15} />
        <StatCard icon={ServerCog} label="Backend" value={ready.state.status === 'success' ? (ready.state.data.status === 'ready' ? 'Ready' : 'Degraded') : ready.state.status === 'error' ? 'Offline' : '…'} color="bg-gradient-to-br from-violet-400 to-purple-500" delay={0.2} />
        <StatCard icon={ShieldCheck} label="Account" value={me.state.status === 'success' ? 'Verified' : me.state.status === 'error' ? 'Unverified' : '…'} color="bg-gradient-to-br from-amber-400 to-orange-500" delay={0.25} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 md:gap-4 mb-8">
        {actions.map(({ icon: Icon, label, sub, gradient, onClick, href, to }, i) => {
          const cls = `bg-gradient-to-br ${gradient} p-5 md:p-6 rounded-2xl text-white text-left shadow-glass flex items-start gap-4 hover:-translate-y-1 transition-transform duration-200`;
          const body = (
            <>
              <div className="w-11 h-11 rounded-xl bg-white/20 flex items-center justify-center backdrop-blur-sm flex-shrink-0" aria-hidden="true"><Icon size={22} /></div>
              <div><p className="font-display font-bold text-base md:text-lg">{label}</p><p className="text-white/80 text-sm">{sub}</p></div>
            </>
          );
          return (
            <motion.div key={label} initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.3 + i * 0.1 }}>
              {to ? <Link to={to} className={`${cls} h-full`}>{body}</Link>
                : href ? <a href={href} className={`${cls} h-full`}>{body}</a>
                : <button type="button" onClick={onClick} className={`${cls} w-full h-full`}>{body}</button>}
            </motion.div>
          );
        })}
      </div>

      <section id="collections" aria-labelledby="collections-heading">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 id="collections-heading" className="font-display font-bold text-lg text-slate-800 dark:text-slate-100 flex items-center gap-2">
            <Clock size={18} className="text-brand-500" aria-hidden="true" /> Your Collections
          </h2>
          <div className="flex flex-wrap items-center gap-3">
            <SearchField label="Search collections" placeholder="Search collections…" value={query} onChange={(v) => { setQuery(v); setOffset(0); }} />
            <Button variant="ghost" size="sm" onClick={openCreate}>+ New Collection</Button>
          </div>
        </div>

        {message ? <div className="mb-4"><Notice kind={message.kind}>{message.text}</Notice></div> : null}

        {collections.status === 'loading' ? (
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4" aria-hidden="true">
            {[1, 2, 3].map((i) => <div key={i} className="h-28 rounded-2xl bg-white dark:bg-surface-darkcard animate-pulse" />)}
          </div>
        ) : collections.status === 'error' ? (
          <div className="flex flex-col gap-3 items-start">
            <Notice kind="error">{describeError(collections.error)}</Notice>
            <Button variant="secondary" size="sm" onClick={reload}>Retry</Button>
          </div>
        ) : all.length === 0 ? (
          <div className="bg-white dark:bg-surface-darkcard rounded-2xl shadow-neu dark:shadow-neu-dark text-center py-12 px-4">
            <div className="flex flex-col items-center gap-3">
              <div className="w-16 h-16 rounded-2xl bg-brand-50 dark:bg-brand-500/10 flex items-center justify-center" aria-hidden="true"><FolderPlus size={32} className="text-brand-400" /></div>
              <p className="font-display font-semibold text-slate-600 dark:text-slate-300">No collections yet</p>
              <p className="text-sm text-slate-400">Create one for a subject or course, then upload your PDFs to it.</p>
              <Button onClick={openCreate} className="mt-2">Get Started</Button>
            </div>
          </div>
        ) : filtered.length === 0 ? (
          <p className="text-center py-10 text-slate-500 dark:text-slate-400 font-display font-semibold">No collections match “{query.trim()}”.</p>
        ) : (
          <>
            <ul className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
              {pageItems.map((c, i) => (
                <motion.li key={c.id} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }} whileHover={{ y: -3 }} className="group relative bg-white dark:bg-surface-darkcard rounded-2xl p-5 shadow-neu dark:shadow-neu-dark border border-white/60 dark:border-slate-700/40 hover:border-brand-300 dark:hover:border-brand-500/40 transition-all">
                  <button type="button" onClick={() => setPendingDelete(c)} aria-label={`Delete collection ${c.name}`} className="absolute top-3 right-3 w-7 h-7 rounded-lg bg-red-50 dark:bg-red-500/10 flex items-center justify-center text-red-400 hover:text-red-600 md:opacity-0 md:group-hover:opacity-100 focus:opacity-100 transition-all">
                    <Trash2 size={13} aria-hidden="true" />
                  </button>
                  <Link to={`/collections/${c.id}`} className="block rounded-xl">
                    <div className="flex items-start gap-3 pr-6">
                      <div className="w-10 h-10 rounded-xl bg-brand-50 dark:bg-brand-500/10 flex items-center justify-center flex-shrink-0" aria-hidden="true"><FolderOpen size={18} className="text-brand-500" /></div>
                      <div className="min-w-0">
                        <h3 className="font-display font-semibold text-slate-800 dark:text-slate-100 break-words">{c.name}</h3>
                        {c.description ? <p className="text-xs text-slate-400 mt-0.5 line-clamp-2 break-words">{c.description}</p> : null}
                      </div>
                    </div>
                    <div className="mt-3 flex items-center justify-between">
                      <span className="flex items-center gap-1 text-xs text-slate-400"><BookOpen size={11} aria-hidden="true" /> {c.document_count} {c.document_count === 1 ? 'document' : 'documents'}</span>
                      <span className="text-xs font-display font-semibold text-brand-500">Open →</span>
                    </div>
                  </Link>
                </motion.li>
              ))}
            </ul>
            <Pagination total={filtered.length} limit={COLLECTION_PAGE_SIZE} offset={safeOffset} onChange={setOffset} />
          </>
        )}
      </section>

      {pendingDelete ? (
        <ConfirmDialog
          title="Delete this collection?"
          message={`“${pendingDelete.name}” and all of its documents, topics, questions and quiz history will be permanently deleted.`}
          confirmLabel="Delete collection"
          busy={deleting}
          onConfirm={() => void confirmDelete()}
          onCancel={() => setPendingDelete(null)}
        />
      ) : null}
    </div>
  );
}
