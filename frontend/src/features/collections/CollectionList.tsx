//frontend/src/features/collections/CollectionForm.tsx
import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { createCollection, listCollections } from '../../api/endpoints';
import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Notice } from '../../components/ui/Notice';
import { Pagination } from '../../components/ui/Pagination';
import { COLLECTION_PAGE_SIZE } from '../../config/limits';
import { useResource } from '../../hooks/useResource';
import { CollectionForm } from './CollectionForm';
import './collections.css';

export function CollectionList() {
  const api = useApi();
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const [created, setCreated] = useState<string | null>(null);
  const load = useCallback(
    (signal: AbortSignal) => listCollections(api, { limit: COLLECTION_PAGE_SIZE, offset }, signal),
    [api, offset],
  );
  const { state, reload, refresh } = useResource(load);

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
              if (offset === 0) refresh();
              else setOffset(0);
            }}
          />
        </Card>
      ) : null}

      <div className="section">
        <ResourceBody state={state} reload={reload}>
          {(page) =>
            page.items.length === 0 ? (
              <Card>
                <div className="empty">
                  <p><strong>No collections yet.</strong></p>
                  <p>Create one for a subject or course, then upload your PDFs to it.</p>
                </div>
              </Card>
            ) : (
              <>
                <ul className="grid" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
                  {page.items.map((collection) => (
                    <li key={collection.id}>
                      <Link className="card collection-card" to={`/collections/${collection.id}`}>
                        <h3>{collection.name}</h3>
                        {collection.description ? <p>{collection.description}</p> : null}
                        <p>{collection.document_count} {collection.document_count === 1 ? 'document' : 'documents'}</p>
                      </Link>
                    </li>
                  ))}
                </ul>
                <Pagination total={page.total} limit={page.limit} offset={page.offset} onChange={setOffset} />
              </>
            )
          }
        </ResourceBody>
      </div>
    </section>
  );
}