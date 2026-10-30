# Cogniva LK frontend

React + TypeScript + Vite. Talks to the FastAPI backend in `../backend`.

## Run

    cp .env.example .env      # set VITE_CLERK_PUBLISHABLE_KEY (publishable key only)
    npm install
    npm run dev               # http://localhost:3000

The dev server is pinned to port 3000 (`strictPort`) because the backend's CORS list and
`CLERK_AUTHORIZED_PARTIES` default to `http://localhost:3000`. The backend must be running on
`VITE_API_BASE_URL` (default `http://127.0.0.1:8000`).

## Checks

    npm run typecheck && npm run lint && npm test && npm run build

## Theming

All literal colors live in `src/styles/theme.css` (light and dark). A test fails if a color
literal appears anywhere else in `src/`.
