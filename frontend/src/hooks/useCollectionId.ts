import { useParams } from 'react-router-dom';

export function useCollectionId(): string {
  const { collectionId } = useParams();
  if (!collectionId) throw new Error('useCollectionId needs a :collectionId route');
  return collectionId;
}
