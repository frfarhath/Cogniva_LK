//frontend/src/main.tsx
import { ClerkProvider } from '@clerk/clerk-react';
import { MotionConfig } from 'framer-motion';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { ApiProvider } from './auth/ApiProvider';
import { ErrorBoundary } from './components/ErrorBoundary';
import { env } from './config/env';
import { ConfigErrorPage } from './pages/ConfigErrorPage';
import { ThemeProvider } from './theme/ThemeProvider';
import './styles/theme.css';
import './index.css';

const root = createRoot(document.getElementById('root')!);

root.render(
  <StrictMode>
    <MotionConfig reducedMotion="user">
      <ThemeProvider>
        <ErrorBoundary>
          {env.clerkPublishableKey ? (
            <ClerkProvider publishableKey={env.clerkPublishableKey} afterSignOutUrl="/sign-in">
              <ApiProvider>
                <App />
              </ApiProvider>
            </ClerkProvider>
          ) : (
            <ConfigErrorPage />
          )}
        </ErrorBoundary>
      </ThemeProvider>
    </MotionConfig>
  </StrictMode>,
);
