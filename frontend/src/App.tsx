//frontend/src/App.tsx
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './auth/ProtectedRoute';
import { PageLayout } from './components/layout/PageLayout';
import { CollectionPage } from './features/collections/CollectionPage';
import { SessionPage } from './features/session/SessionPage';
import { SignInPage, SignUpPage } from './pages/AuthPages';
import { DashboardPage } from './pages/DashboardPage';
import { EBooksPage } from './pages/EBooksPage';
import { NotFoundPage } from './pages/NotFoundPage';

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/sign-in/*" element={<SignInPage />} />
        <Route path="/sign-up/*" element={<SignUpPage />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<PageLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="ebooks" element={<EBooksPage />} />
            <Route path="collections/:collectionId" element={<CollectionPage />} />
            <Route path="collections/:collectionId/documents/:documentId" element={<SessionPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
