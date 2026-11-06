//frontend/src/test/renderTab.tsx

import { render } from '@testing-library/react';
import type { ReactElement } from 'react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

/**
 * Renders a tab component at a collection URL so useCollectionId() works.
 * An optional path allows tests to provide query parameters.
 */
export function renderTab(
  ui: ReactElement,
  path = '/collections/c1/tab',
) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route
          path="collections/:collectionId/tab"
          element={ui}
        />
      </Routes>
    </MemoryRouter>,
  );
}
