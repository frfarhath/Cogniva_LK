import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// Port 3000 is deliberate: the backend's CORS and Clerk "azp" allow-list default to
// http://localhost:3000, so strictPort makes a port clash fail loudly instead of drifting.
export default defineConfig({
  plugins: [react()],
  server: { host: 'localhost', port: 3000, strictPort: true },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
});
