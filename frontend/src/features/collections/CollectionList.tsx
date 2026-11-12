//frontend/src/features/collections/CollectionList.tsx
import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { createCollection, listCollections } from '../../api/endpoints';
import type { Collection, Page } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Icon } from '../../components/ui/Icon';
import { Notice } from '../../components/ui/Notice';
import { Pagination } from '../../components/ui/Pagination';
import { SearchField } from '../../components/ui/SearchField';
import { COLLECTION_PAGE_SIZE } from '../../config/limits';
import { useResource } from '../../hooks/useResource';
import { asSinglePage, fetchAllPages } from '../../lib/fetchAll';
import { CollectionForm } from './CollectionForm';
import { useCollectionsSync } from './CollectionsContext';
import './collections.css';

export function CollectionList() {
  const api = useApi();
  const { bump } = useCollectionsSync();
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const [created, setCreated] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const searching = query.trim().length > 0;

  const load = useCallback(
    (signal: AbortSignal): Promise<Page<Collection>> =>
      searching
        ? fetchAllPages(
            (o) => listCollections(api, { limit: COLLECTION_PAGE_SIZE, offset: o }, signal),
            COLLECTION_PAGE_SIZE,
          ).then((items) => asSinglePage(items, COLLECTION_PAGE_SIZE))
        : listCollections(api, { limit: COLLECTION_PAGE_SIZE, offset }, signal),
    [api, offset, searching],
  );
  const { state, reload, refresh } = useResource(load);
  const needle = query.trim().toLowerCase();

  return (
    <section aria-labelledby="collections-heading">
      <div className="page-head">
        <h2 id="collections-heading">Your collections</h2>
        {!creating ? <Button variant="primary" onClick={() => { setCreating(true); setCreated(null); }}>New collection</Button> : null}
      </div>

      {created ? <Notice kind="success">Collection “{created}” created.</Notice> : null}
      {creating ? (
        <Card title="New collection">
          <CollectionForm
            submitLabel="Create collection"
            onCancel={() => setCreating(false)}
            onSubmit={async (values) => {
              const collection = await createCollection(api, values);
              setCreating(false);
              setCreated(collection.name);
              bump();
              if (offset === 0) refresh();
              else setOffset(0);
            }}
          />
        </Card>
      ) : null}

      <div className="section stack">
        <SearchField label="Search collections" placeholder="Search collections…" value={query} onChange={setQuery} />
        <ResourceBody state={state} reload={reload}>
          {(page) => {
            const visible = searching
              ? page.items.filter((c) => `${c.name} ${c.description ?? ''}`.toLowerCase().includes(needle))
              : page.items;
            if (page.items.length === 0) {
              return (
                <Card>
                  <div className="empty">
                    <p><strong>No collections yet.</strong></p>
                    <p>Create one for a subject or course, then upload your PDFs to it.</p>
                  </div>
                </Card>
              );
            }
            if (visible.length === 0) {
              return (
                <Card>
                  <div className="empty"><p><strong>No collections match “{query.trim()}”.</strong></p></div>
                </Card>
              );
            }
            return (
              <>
                <ul className="grid" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
                  {visible.map((collection) => (
                    <li key={collection.id}>
                      <Link className="card collection-card" to={`/collections/${collection.id}`}>
                        <span className="collection-card__icon"><Icon name="folder" size={22} /></span>
                        <h3>{collection.name}</h3>
                        {collection.description ? <p>{collection.description}</p> : null}
                        <p>{collection.document_count} {collection.document_count === 1 ? 'document' : 'documents'}</p>
                      </Link>
                    </li>
                  ))}
                </ul>
                <Pagination total={page.total} limit={page.limit} offset={page.offset} onChange={setOffset} />
              </>
            );
          }}
        </ResourceBody>
      </div>
    </section>
  );
}
