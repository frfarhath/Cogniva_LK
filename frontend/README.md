# Cogniva LK frontend

React + TypeScript + Vite + Tailwind. Talks to the FastAPI backend in `../backend`.
The UI follows the StudyMate AI design (sidebar, soft "neu" cards, gradient accents, animated chat and quiz).

## Run

    cp .env.example .env      # set VITE_CLERK_PUBLISHABLE_KEY (publishable key only)
    npm install
    npm run dev               # http://localhost:3000

The dev server is pinned to port 3000 (`strictPort`) because the backend's CORS list and
`CLERK_AUTHORIZED_PARTIES` default to `http://localhost:3000`. The backend must be running on
`VITE_API_BASE_URL` (default `http://127.0.0.1:8000`).

## Your logo

Replace `src/assets/logo.png` (used in the sidebar, mobile menu and sign-in pages) and
`public/logo.png` (browser tab icon) with your own image. A placeholder "C" logo is included.

## Changing colours

Every colour lives in **`src/styles/theme.css`** as CSS variables (R G B channels). Tailwind reads them,
so nothing else needs editing:

| Want to change             | Edit                                              |
| -------------------------- | ------------------------------------------------- |
| Buttons, links, highlights | `--brand-50` … `--brand-700`                      |
| Gradient (logo text, primary buttons, active nav) | `--brand-start`, `--brand-mid`, `--brand-end` |
| Page and card backgrounds  | `--surface-light`, `--surface-card`, `--surface-dark`, `--surface-darkcard` |
| Soft shadows / glass       | `--neu-*`, `--glass-*`                            |

A test (`src/test/tokens.test.ts`) fails if a literal colour appears anywhere else in `src/`.

## Structure

- `components/layout` – sidebar (Dashboard, E-Books, Create Collection, collections + their documents), mobile menu, navbar
- `features/collections` – collections context, create dialog, collection page (upload + document search)
- `features/documents` – upload panel and document cards
- `features/session` – study session: documents panel, chat, practice questions, quiz, progress
- `pages` – dashboard, official e-books, sign-in / sign-up

## Checks

    npm run typecheck && npm run lint && npm test && npm run build
