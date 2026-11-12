//frontend/src/features/collections/CreateCollectionModal.tsx
import { useNavigate } from 'react-router-dom';
import { createCollection } from '../../api/endpoints';
import { useApi } from '../../auth/ApiProvider';
import { Modal } from '../../components/ui/Modal';
import { CollectionForm } from './CollectionForm';
import { useCollections } from './CollectionsContext';

/** "New Collection" dialog opened from the sidebar and the dashboard. Opens the new collection on success. */
export function CreateCollectionModal() {
  const api = useApi();
  const navigate = useNavigate();
  const { createOpen, closeCreate, bump } = useCollections();

  return (
    <Modal open={createOpen} onClose={closeCreate} title="New collection">
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-5">
        Create a collection for a subject or course, then upload your PDFs to it.
      </p>
      <CollectionForm
        submitLabel="Create collection"
        onCancel={closeCreate}
        onSubmit={async (values) => {
          const collection = await createCollection(api, values);
          bump();
          closeCreate();
          navigate(`/collections/${collection.id}`);
        }}
      />
    </Modal>
  );
}
