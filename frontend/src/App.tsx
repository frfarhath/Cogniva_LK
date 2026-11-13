
// frontend/src/App.tsx
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from '@clerk/clerk-react';
import { ProtectedRoute } from './auth/ProtectedRoute';
import { PageLayout } from './components/layout/PageLayout';
import { CollectionPage } from './features/collections/CollectionPage';
import { SessionPage } from './features/session/SessionPage';
import { SignInPage, SignUpPage } from './pages/AuthPages';
import { DashboardPage } from './pages/DashboardPage';
import { EBooksPage } from './pages/EBooksPage';
import { LandingPage } from './pages/LandingPage';
import { NotFoundPage } from './pages/NotFoundPage';

function HomeRoute() {
  const { isLoaded, isSignedIn } = useAuth();

  if (!isLoaded) return null;

  return isSignedIn ? <Navigate to="/dashboard" replace /> : <LandingPage />;
}

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomeRoute />} />
        <Route path="/sign-in/*" element={<SignInPage />} />
        <Route path="/sign-up/*" element={<SignUpPage />} />

        <Route element={<ProtectedRoute />}>
          <Route element={<PageLayout />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/ebooks" element={<EBooksPage />} />
            <Route path="/collections/:collectionId" element={<CollectionPage />} />
            <Route
              path="/collections/:collectionId/documents/:documentId"
              element={<SessionPage />}
            />
          </Route>
        </Route>

        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  );
}
