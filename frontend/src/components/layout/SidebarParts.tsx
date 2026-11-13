//frontend/src/components/layout/SidebarParts.tsx
import { useClerk, useUser } from '@clerk/clerk-react';
import { AnimatePresence, motion } from 'framer-motion';
import { BookOpen, ChevronDown, FolderOpen, FolderPlus, LayoutDashboard, Library, LogOut, Plus } from 'lucide-react';
import { useCallback, useMemo, useState } from 'react';
import { NavLink, useMatch } from 'react-router-dom';
import { listDocuments } from '../../api/endpoints';
import { useApi } from '../../auth/ApiProvider';
import { POLL_MS, DOCUMENT_PAGE_SIZE } from '../../config/limits';
import { useCollections } from '../../features/collections/CollectionsContext';
import { useResource } from '../../hooks/useResource';
import { hasActiveDocuments } from '../../lib/documentStatus';
import { SearchField } from '../ui/SearchField';

const linkClass = (isActive: boolean, expanded: boolean) =>
  `flex items-center gap-3 rounded-2xl font-display font-semibold text-sm transition-all duration-200 ${expanded ? 'px-3 py-3' : 'px-3 py-3 justify-center'} ${
    isActive
      ? 'bg-brand-gradient text-white shadow-glow'
      : 'text-slate-500 dark:text-slate-400 hover:bg-brand-50 dark:hover:bg-brand-500/10 hover:text-brand-600 dark:hover:text-brand-400'
  }`;

const label = (expanded: boolean, text: string) =>
  expanded ? <span className="whitespace-nowrap truncate">{text}</span> : null;

/** Documents of the open collection, shown under it in the sidebar. */
function ActiveCollectionDocs({ collectionId, onNavigate }: { collectionId: string; onNavigate?: () => void }) {
  const api = useApi();
  const { version } = useCollections();
  const load = useCallback(
    (signal: AbortSignal) => listDocuments(api, collectionId, { limit: DOCUMENT_PAGE_SIZE, offset: 0 }, signal),
    [api, collectionId],
  );
  const { state } = useResource(load, { refreshKey: version, refreshMs: POLL_MS, shouldRefresh: hasActiveDocuments });

  if (state.status !== 'success') return <p className="pl-10 py-1 text-xs text-slate-400">{state.status === 'error' ? 'Could not load documents.' : 'Loading…'}</p>;
  if (state.data.items.length === 0) return <p className="pl-10 py-1 text-xs text-slate-400">No documents yet.</p>;
  return (
    <ul className="ml-5 pl-3 border-l border-slate-200 dark:border-slate-700 flex flex-col gap-0.5 my-1">
      {state.data.items.map((d) => {
        const usable = d.status === 'ready' || d.status === 'partially_failed';
        return (
          <li key={d.id}>
            {usable ? (
              <NavLink
                to={`/collections/${collectionId}/documents/${d.id}`}
                onClick={onNavigate}
                className={({ isActive }) => `flex items-center gap-2 px-2 py-1.5 rounded-xl text-xs font-body transition-colors ${isActive ? 'bg-brand-100 text-brand-700 dark:bg-brand-500/20 dark:text-brand-300 font-semibold' : 'text-slate-500 dark:text-slate-400 hover:bg-brand-50 dark:hover:bg-brand-500/10'}`}
              >
                <BookOpen size={13} className="flex-shrink-0" aria-hidden="true" />
                <span className="truncate">{d.original_filename}</span>
              </NavLink>
            ) : (
              <span className="flex items-center gap-2 px-2 py-1.5 text-xs text-slate-400" title="Still processing or failed">
                <BookOpen size={13} className="flex-shrink-0" aria-hidden="true" />
                <span className="truncate">{d.original_filename}</span>
              </span>
            )}
          </li>
        );
      })}
    </ul>
  );
}

export function SidebarContent({ expanded, onNavigate }: { expanded: boolean; onNavigate?: () => void }) {
  const { collections, openCreate } = useCollections();
  const match = useMatch('/collections/:collectionId/*');
  const activeId = match?.params.collectionId;
  const [query, setQuery] = useState('');
  const needle = query.trim().toLowerCase();

  const items = useMemo(() => {
    if (collections.status !== 'success') return [];
    return needle ? collections.data.filter((c) => c.name.toLowerCase().includes(needle)) : collections.data;
  }, [collections, needle]);

  return (
    <div className="flex-1 min-h-0 flex flex-col">
      <nav aria-label="Main" className="px-3 flex flex-col gap-1">
        <NavLink to="/dashboard" end aria-label="Dashboard" onClick={onNavigate} className={({ isActive }) => linkClass(isActive, expanded)}>
          <LayoutDashboard size={20} className="flex-shrink-0" aria-hidden="true" />
          {label(expanded, 'Dashboard')}
        </NavLink>
        <NavLink to="/ebooks" aria-label="Official E-Books" onClick={onNavigate} className={({ isActive }) => linkClass(isActive, expanded)}>
          <Library size={20} className="flex-shrink-0" aria-hidden="true" />
          {label(expanded, 'Official E-Books')}
        </NavLink>
       
<button
  type="button"
  aria-label="Create collection"
  onClick={() => {
    onNavigate?.();
    openCreate();
  }}
  className={`flex items-center gap-3 rounded-2xl font-display font-semibold text-sm transition-all duration-200 ${
    expanded ? 'px-3 py-3' : 'px-3 py-3 justify-center'
  } text-slate-500 dark:text-slate-400 hover:bg-brand-50 dark:hover:bg-brand-500/10 hover:text-brand-600 dark:hover:text-brand-400 active:bg-brand-gradient active:text-white active:shadow-glow`}
>
  <FolderPlus size={20} className="flex-shrink-0" aria-hidden="true" />
  {label(expanded, 'Create Collection')}
</button>

      </nav>

      {expanded && (
        <nav aria-label="Collections" className="flex-1 min-h-0 flex flex-col mt-4 px-3">
          <div className="flex items-center justify-between px-2 mb-2">
            <p className="text-xs font-display font-bold uppercase tracking-wider text-slate-400">
              Collections{collections.status === 'success' ? ` (${collections.data.length})` : ''}
            </p>
            <button type="button" onClick={() => { onNavigate?.(); openCreate(); }} aria-label="New collection" className="w-6 h-6 rounded-lg flex items-center justify-center text-slate-400 hover:text-brand-500 hover:bg-brand-50 dark:hover:bg-brand-500/10 transition-colors">
              <Plus size={14} aria-hidden="true" />
            </button>
          </div>

          {collections.status === 'success' && collections.data.length > 6 ? (
            <SearchField label="Search collections" placeholder="Search…" value={query} onChange={setQuery} className="mb-2 [&_input]:py-2 [&_input]:text-xs" />
          ) : null}

          <div className="flex-1 min-h-0 overflow-y-auto pb-2 -mr-1 pr-1" style={{ scrollbarWidth: 'thin' }}>
            {collections.status === 'loading' ? (
              <div className="flex flex-col gap-2" aria-hidden="true">
                {[0, 1, 2].map((i) => <div key={i} className="h-9 rounded-xl bg-slate-100 dark:bg-slate-800 animate-pulse" />)}
              </div>
            ) : collections.status === 'error' ? (
              <p className="px-2 text-xs text-red-400">Could not load collections.</p>
            ) : collections.data.length === 0 ? (
              <p className="px-2 text-xs text-slate-400">No collections yet. Create your first one above.</p>
            ) : items.length === 0 ? (
              <p className="px-2 text-xs text-slate-400">No collections match “{query.trim()}”.</p>
            ) : (
              <ul className="flex flex-col gap-0.5">
                {items.map((c) => {
                  const active = c.id === activeId;
                  return (
                    <li key={c.id}>
                      <NavLink
                        to={`/collections/${c.id}`}
                        onClick={onNavigate}
                        aria-current={active ? 'page' : undefined}
                        className={`flex items-center gap-2 px-3 py-2 rounded-xl text-sm font-display font-semibold transition-all ${active ? 'bg-brand-50 text-brand-600 dark:bg-brand-500/10 dark:text-brand-400' : 'text-slate-600 dark:text-slate-300 hover:bg-brand-50 dark:hover:bg-brand-500/10 hover:text-brand-600 dark:hover:text-brand-400'}`}
                      >
                        <FolderOpen size={16} className={`flex-shrink-0 ${active ? '' : 'opacity-60'}`} aria-hidden="true" />
                        <span className="truncate flex-1">{c.name}</span>
                        <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-700 text-slate-500 dark:text-slate-300 font-bold">{c.document_count}</span>
                        {active && <ChevronDown size={14} className="flex-shrink-0" aria-hidden="true" />}
                      </NavLink>
                      <AnimatePresence initial={false}>
                        {active && (
                          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                            <ActiveCollectionDocs collectionId={c.id} onNavigate={onNavigate} />
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </nav>
      )}
    </div>
  );
}

/** Signed-in user and sign-out, styled like the StudyMate sidebar footer. */
export function UserBlock({ expanded, onNavigate }: { expanded: boolean; onNavigate?: () => void }) {
  const { user } = useUser();
  const { signOut } = useClerk();
  const name = user?.username ?? user?.firstName ?? user?.primaryEmailAddress?.emailAddress ?? 'Account';
  const email = user?.primaryEmailAddress?.emailAddress ?? '';
  return (
    <>
      <div className={`flex items-center gap-3 px-3 py-2 ${!expanded ? 'justify-center' : ''}`}>
        <div className="w-8 h-8 rounded-xl bg-brand-gradient flex items-center justify-center text-white text-sm font-bold flex-shrink-0" aria-hidden="true">
          {name[0]?.toUpperCase()}
        </div>
        {expanded && (
          <div className="min-w-0">
            <p className="font-display text-sm font-semibold text-slate-800 dark:text-slate-200 truncate">{name}</p>
            {email ? <p className="text-xs text-slate-400 truncate">{email}</p> : null}
          </div>
        )}
      </div>
      <button
        type="button"
        onClick={() => { onNavigate?.(); void signOut(); }}
        aria-label="Sign out"
        className={`flex items-center gap-3 px-3 py-2 rounded-xl text-slate-400 hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10 transition-all ${!expanded ? 'justify-center' : ''}`}
      >
        <LogOut size={18} className="flex-shrink-0" aria-hidden="true" />
        {expanded && <span className="text-sm font-display font-semibold whitespace-nowrap">Sign Out</span>}
      </button>
    </>
  );
}
