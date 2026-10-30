//frontend/src/features/doccuments/UploadPanel.tsx
import { useRef, useState, type DragEvent } from 'react';
import { uploadDocuments } from '../../api/endpoints';
import { describeError } from '../../api/errors';
import type { UploadResponse, UploadResult } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Notice } from '../../components/ui/Notice';
import { MAX_FILES_PER_UPLOAD, MAX_UPLOAD_MB } from '../../config/limits';
import { formatBytes } from '../../lib/format';
import { validateFiles } from '../../lib/uploadValidation';
import './documents.css';

const OUTCOME: Record<UploadResult['outcome'], { label: string; kind: 'success' | 'info' | 'error'; glyph: string }> = {
  accepted: { label: 'Accepted for processing', kind: 'success', glyph: '✓' },
  duplicate: { label: 'Already in this collection', kind: 'info', glyph: 'i' },
  rejected: { label: 'Rejected', kind: 'error', glyph: '✕' },
};

export function UploadPanel({ collectionId, onUploaded }: { collectionId: string; onUploaded: () => void }) {
  const api = useApi();
  const inputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [problems, setProblems] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState<UploadResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  function addFiles(incoming: File[]) {
    const { accepted, problems: found } = validateFiles(incoming, files);
    setFiles(accepted);
    setProblems(found);
    setResult(null);
    setError(null);
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    if (!uploading) addFiles([...event.dataTransfer.files]);
  }

  async function upload() {
    if (uploading || files.length === 0) return;
    setUploading(true);
    setError(null);
    setResult(null);
    try {
      const response = await uploadDocuments(api, collectionId, files);
      setResult(response);
      setFiles([]);
      onUploaded();
    } catch (e) {
      setError(describeError(e)); // selection is kept; the user decides whether to resend
    } finally {
      setUploading(false);
    }
  }

  return (
    <Card title="Upload PDFs">
      <div className="stack">
        <label
          className={`dropzone${dragging ? ' dropzone--active' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
        >
          <strong>Drop PDF files here, or choose files</strong>
          <span className="muted">Up to {MAX_FILES_PER_UPLOAD} files, {MAX_UPLOAD_MB} MB each. Scanned (image-only) PDFs are not supported.</span>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept=".pdf,application/pdf"
            aria-label="Choose PDF files"
            disabled={uploading}
            onChange={(e) => {
              addFiles([...(e.target.files ?? [])]);
              if (inputRef.current) inputRef.current.value = '';
            }}
          />
        </label>

        {problems.length > 0 ? (
          <Notice kind="warning">
            <ul style={{ margin: 0, paddingLeft: '1.2rem' }}>{problems.map((p) => <li key={p}>{p}</li>)}</ul>
          </Notice>
        ) : null}

        {files.length > 0 ? (
          <>
            <ul className="file-list" aria-label="Selected files">
              {files.map((file) => (
                <li key={`${file.name}-${file.size}`}>
                  <span><strong>{file.name}</strong> <span className="muted">({formatBytes(file.size)})</span></span>
                  <Button disabled={uploading} aria-label={`Remove ${file.name}`}
                    onClick={() => setFiles(files.filter((f) => f !== file))}>Remove</Button>
                </li>
              ))}
            </ul>
            <div>
              <Button variant="primary" onClick={upload} disabled={uploading}>
                {uploading ? 'Uploading…' : `Upload ${files.length} ${files.length === 1 ? 'file' : 'files'}`}
              </Button>
            </div>
          </>
        ) : null}

        {error ? <Notice kind="error">{error} Your selection is kept; check the document list before sending again.</Notice> : null}

        {result ? (
          <div className="stack" aria-live="polite">
            <Notice kind={result.accepted > 0 ? 'success' : 'warning'}>
              {result.accepted} accepted, {result.duplicates} duplicate, {result.rejected} rejected.
            </Notice>
            <ul className="file-list" aria-label="Upload results">
              {result.results.map((r, index) => {
                const info = OUTCOME[r.outcome];
                return (
                  <li key={`${r.filename}-${index}`}>
                    <span><strong>{r.filename}</strong>{r.outcome === 'rejected' && r.message ? <span className="muted"> — {r.message}</span> : null}</span>
                    <span className={`badge badge--${info.kind}`}><span aria-hidden="true">{info.glyph}</span> {info.label}</span>
                  </li>
                );
              })}
            </ul>
          </div>
        ) : null}
      </div>
    </Card>
  );
}