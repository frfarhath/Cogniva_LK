//frontend/src/lib/uploadValidation.ts
import { MAX_FILES_PER_UPLOAD, MAX_UPLOAD_MB } from '../config/limits';

export interface ValidationResult {
  accepted: File[];
  problems: string[];
}

/** Adds `incoming` to `existing` (same name+size counts as a duplicate) and reports what was refused. */
export function validateFiles(incoming: File[], existing: File[] = []): ValidationResult {
  const accepted = [...existing];
  const problems: string[] = [];
  const maxBytes = MAX_UPLOAD_MB * 1024 * 1024;
  for (const file of incoming) {
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      problems.push(`${file.name}: only .pdf files are accepted.`);
    } else if (file.size === 0) {
      problems.push(`${file.name}: the file is empty.`);
    } else if (file.size > maxBytes) {
      problems.push(`${file.name}: larger than ${MAX_UPLOAD_MB} MB.`);
    } else if (accepted.some((f) => f.name === file.name && f.size === file.size)) {
      problems.push(`${file.name}: already selected.`);
    } else if (accepted.length >= MAX_FILES_PER_UPLOAD) {
      problems.push(`${file.name}: at most ${MAX_FILES_PER_UPLOAD} files per upload.`);
    } else {
      accepted.push(file);
    }
  }
  return { accepted, problems };
}