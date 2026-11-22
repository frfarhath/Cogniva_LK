//frontend/src/features/documents/UploadPanel.tsx
import { FileText, UploadCloud, X } from 'lucide-react';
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
import { ProcessingCard } from './ProcessingCard';

const OUTCOME: Record<UploadResult['outcome'], { label: string; cls: string; glyph: string }> = {
  accepted: { label: 'Accepted for processing', cls: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-400', glyph: '✓' },
  duplicate: { label: 'Already in this collection', cls: 'bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-400', glyph: 'i' },
  rejected: { label: 'Rejected', cls: 'bg-red-100 text-red-600 dark:bg-red-500/20 dark:text-red-400', glyph: '✕' },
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
      <div className="flex flex-col gap-4">
        <label
          className={`relative flex flex-col items-center gap-3 text-center border-2 border-dashed rounded-2xl p-8 md:p-10 cursor-pointer transition-all focus-within:ring-2 focus-within:ring-brand-500 ${
            dragging ? 'border-brand-500 bg-brand-50 dark:bg-brand-500/10' : 'border-slate-200 dark:border-slate-600 hover:border-brand-400 hover:bg-brand-50 dark:hover:bg-brand-500/5'
          }`}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
        >
          <div className="w-14 h-14 rounded-xl bg-slate-100 dark:bg-slate-700 flex items-center justify-center" aria-hidden="true">
            <UploadCloud size={28} className="text-slate-400" />
          </div>
          <strong className="font-display font-semibold text-slate-600 dark:text-slate-300">Drop PDF files here, or choose files</strong>
          <span className="text-sm text-slate-400">Up to {MAX_FILES_PER_UPLOAD} files, {MAX_UPLOAD_MB} MB each. Scanned (image-only) PDFs are not supported.</span>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept=".pdf,application/pdf"
            aria-label="Choose PDF files"
            disabled={uploading}
            className="sr-only"
            onChange={(e) => {
              addFiles([...(e.target.files ?? [])]);
              if (inputRef.current) inputRef.current.value = '';
            }}
          />
        </label>

        {problems.length > 0 ? (
          <Notice kind="warning">
            <ul className="list-disc pl-5 m-0">{problems.map((p) => <li key={p}>{p}</li>)}</ul>
          </Notice>
        ) : null}

        {files.length > 0 ? (
          <>
            <ul className="flex flex-col gap-2" aria-label="Selected files">
              {files.map((file) => (
                <li key={`${file.name}-${file.size}`} className="flex items-center justify-between gap-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5">
                  <span className="flex items-center gap-3 min-w-0">
                    <FileText size={18} className="text-brand-500 flex-shrink-0" aria-hidden="true" />
                    <span className="min-w-0 text-sm"><strong className="font-display font-semibold text-slate-700 dark:text-slate-200 break-words">{file.name}</strong> <span className="text-slate-400">({formatBytes(file.size)})</span></span>
                  </span>
                  <button type="button" disabled={uploading} aria-label={`Remove ${file.name}`} onClick={() => setFiles(files.filter((f) => f !== file))} className="p-1.5 rounded-lg text-slate-400 hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10 transition-colors disabled:opacity-40">
                    <X size={16} aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
            <div>
              <Button onClick={upload} disabled={uploading} loading={uploading} size="lg" className="w-full sm:w-auto" icon={uploading ? undefined : <UploadCloud size={18} aria-hidden="true" />}>
                {uploading ? 'Uploading…' : `Upload ${files.length} ${files.length === 1 ? 'file' : 'files'}`}
              </Button>
            </div>
          </>
        ) : null}

        {error ? <Notice kind="error">{error} Your selection is kept; check the document list before sending again.</Notice> : null}

        {result ? (
          <div className="flex flex-col gap-3" aria-live="polite">
            <Notice kind={result.accepted > 0 ? 'success' : 'warning'}>
              {result.accepted} accepted, {result.duplicates} duplicate, {result.rejected} rejected.
            </Notice>
            <ul className="flex flex-col gap-2" aria-label="Upload results">
              {result.results
              .filter((r) => r.outcome === 'accepted' && r.document_id)
              .map((r) => (
                <ProcessingCard key={r.document_id} collectionId={collectionId} documentId={r.document_id as string} filename={r.filename} />
              ))}
              {result.results.map((r, index) => {
                const info = OUTCOME[r.outcome];
                return (
                  <li key={`${r.filename}-${index}`} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm">
                    <span className="min-w-0"><strong className="font-display font-semibold text-slate-700 dark:text-slate-200 break-words">{r.filename}</strong>{r.outcome === 'rejected' && r.message ? <span className="text-slate-400"> — {r.message}</span> : null}</span>
                    <span className={`inline-flex items-center gap-1 text-xs px-2.5 py-0.5 rounded-full font-display font-semibold ${info.cls}`}><span aria-hidden="true">{info.glyph}</span> {info.label}</span>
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
