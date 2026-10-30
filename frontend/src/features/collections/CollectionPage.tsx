//frontend/src/features/collections/CollectionPage.tsx
import { useCallback, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { deleteCollection, getCollection, updateCollection } from '../../api/endpoints';
import { ApiError, describeError } from '../../api/errors';
import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { Notice } from '../../components/ui/Notice';
import { Loading } from '../../components/ui/Spinner';
import { useResource } from '../../hooks/useResource';
import { DocumentList } from '../documents/DocumentList';
import { UploadPanel } from '../documents/UploadPanel';
import { CollectionForm } from './CollectionForm';
import './collections.css';

export function CollectionPage() {
  const { collectionId = '' } = useParams();
  const api = useApi();
  const navigate = useNavigate();
  const load = useCallback((signal: AbortSignal) => getCollection(api, collectionId, signal), [api, collectionId]);
  const { state, reload, refresh } = useResource(load);
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  const onDocumentsChanged = useCallback(() => {
    setVersion((v) => v + 1);
    refresh();
  }, [refresh]);

  if (state.status === 'loading') return <Loading label="Loading collection…" />;
  if (state.status === 'error' && state.error instanceof ApiError && state.error.status === 404) {
    return (
      <Card title="Collection not found">
        <p>It may have been deleted, or the link is wrong.</p>
        <Link to="/">Back to your collections</Link>
      </Card>
    );
  }

  return (
    <ResourceBody state={state} reload={reload}>
      {(collection) => (
        <>
          <p><Link to="/">← All collections</Link></p>
          <div className="page-head">
            <div>
              <h1>{collection.name}</h1>
              {collection.description ? <p className="muted">{collection.description}</p> : null}
              <p className="muted">{collection.document_count} {collection.document_count === 1 ? 'document' : 'documents'}</p>
            </div>
            {!editing ? (
              <div className="row">
                <Button onClick={() => setEditing(true)}>Edit</Button>
                <Button variant="danger" onClick={() => { setDeleteError(null); setConfirming(true); }}>Delete</Button>
              </div>
            ) : null}
          </div>

          {deleteError ? <Notice kind="error">{deleteError}</Notice> : null}
          {editing ? (
            <Card title="Edit collection">
              <CollectionForm
                initial={{ name: collection.name, description: collection.description ?? '' }}
                submitLabel="Save changes"
                onCancel={() => setEditing(false)}
                onSubmit={async (values) => {
                  await updateCollection(api, collection.id, values);
                  setEditing(false);
                  refresh();
                }}
              />
            </Card>
          ) : null}

          <div className="section stack">
            <UploadPanel collectionId={collection.id} onUploaded={onDocumentsChanged} />
            <DocumentList collectionId={collection.id} version={version} onChanged={onDocumentsChanged} />
          </div>

          {confirming ? (
            <ConfirmDialog
              title="Delete this collection?"
              message={`“${collection.name}” and all of its documents, topics, questions and quiz history will be permanently deleted.`}
              confirmLabel="Delete collection"
              busy={deleting}
              onCancel={() => setConfirming(false)}
              onConfirm={async () => {
                setDeleting(true);
                try {
                  await deleteCollection(api, collection.id);
                  navigate('/', { replace: true });
                } catch (error) {
                  setDeleteError(describeError(error));
                  setConfirming(false);
                  setDeleting(false);
                }
              }}
            />
          ) : null}
        </>
      )}
    </ResourceBody>
  );
}