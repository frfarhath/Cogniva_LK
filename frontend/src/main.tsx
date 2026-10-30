//frontend/src/main.tsx
import { ClerkProvider } from '@clerk/clerk-react';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { ApiProvider } from './auth/ApiProvider';
import { env } from './config/env';
import { ConfigErrorPage } from './pages/ConfigErrorPage';
import { ThemeProvider } from './theme/ThemeProvider';
import './styles/theme.css';
import './styles/global.css';

const root = createRoot(document.getElementById('root')!);

root.render(
  <StrictMode>
    <ThemeProvider>
      {env.clerkPublishableKey ? (
        <ClerkProvider publishableKey={env.clerkPublishableKey} afterSignOutUrl="/sign-in">
          <ApiProvider>
            <App />
          </ApiProvider>
        </ClerkProvider>
      ) : (
        <ConfigErrorPage />
      )}
    </ThemeProvider>
  </StrictMode>,
);
