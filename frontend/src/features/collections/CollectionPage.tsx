//frontend/src/features/collections/CollectionPage.tsx
import { ArrowLeft, FolderOpen, Pencil, Trash2 } from 'lucide-react';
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
import { useCollections } from './CollectionsContext';

export function CollectionPage() {
  const { collectionId = '' } = useParams();
  const api = useApi();
  const navigate = useNavigate();
  const { bump } = useCollections();
  const load = useCallback((signal: AbortSignal) => getCollection(api, collectionId, signal), [api, collectionId]);
  const { state, reload, refresh } = useResource(load);
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  const onDocumentsChanged = useCallback(() => {
    setVersion((v) => v + 1);
    bump();
    refresh();
  }, [bump, refresh]);

  if (state.status === 'loading') return <Loading label="Loading collection…" />;
  if (state.status === 'error' && state.error instanceof ApiError && state.error.status === 404) {
    return (
      <div className="max-w-2xl mx-auto">
        <Card title="Collection not found">
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-3">It may have been deleted, or the link is wrong.</p>
          <Link to="/" className="text-brand-500 font-display font-semibold hover:text-brand-600">Back to your collections</Link>
        </Card>
      </div>
    );
  }

  return (
    <ResourceBody state={state} reload={reload}>
      {(collection) => (
        <div className="max-w-5xl mx-auto flex flex-col gap-6">
          <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-display font-semibold text-slate-500 hover:text-brand-500 w-fit">
            <ArrowLeft size={14} aria-hidden="true" /> All collections
          </Link>

          <div className="bg-white dark:bg-surface-darkcard rounded-3xl p-6 md:p-8 shadow-neu dark:shadow-neu-dark flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-4 min-w-0">
              <div className="w-14 h-14 rounded-2xl bg-brand-gradient flex items-center justify-center shadow-glow flex-shrink-0" aria-hidden="true">
                <FolderOpen size={26} className="text-white" />
              </div>
              <div className="min-w-0">
                <h1 className="font-display font-bold text-2xl md:text-3xl text-slate-800 dark:text-slate-100 break-words">{collection.name}</h1>
                {collection.description ? <p className="text-slate-500 dark:text-slate-400 mt-1 break-words">{collection.description}</p> : null}
                <p className="text-sm text-slate-400 mt-1">{collection.document_count} {collection.document_count === 1 ? 'document' : 'documents'}</p>
              </div>
            </div>
            {!editing ? (
              <div className="flex items-center gap-2">
                <Button variant="secondary" size="sm" onClick={() => setEditing(true)} icon={<Pencil size={14} aria-hidden="true" />}>Edit</Button>
                <Button variant="danger" size="sm" onClick={() => { setDeleteError(null); setConfirming(true); }} icon={<Trash2 size={14} aria-hidden="true" />}>Delete</Button>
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
                  bump();
                  refresh();
                }}
              />
            </Card>
          ) : null}

          <UploadPanel collectionId={collection.id} onUploaded={onDocumentsChanged} />
          <DocumentList collectionId={collection.id} version={version} onChanged={onDocumentsChanged} />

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
                  bump();
                  navigate('/', { replace: true });
                } catch (error) {
                  setDeleteError(describeError(error));
                  setConfirming(false);
                  setDeleting(false);
                }
              }}
            />
          ) : null}
        </div>
      )}
    </ResourceBody>
  );
}
