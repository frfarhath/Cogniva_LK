import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { PageLayout } from '../components/layout/PageLayout';
import { CollectionPage } from '../features/collections/CollectionPage';
import { SessionPage } from '../features/session/SessionPage';
import { DashboardPage } from '../pages/DashboardPage';
import { EBooksPage } from '../pages/EBooksPage';
import { ThemeProvider } from '../theme/ThemeProvider';
import { makeFakeApi } from './fakeApi';

const api = vi.hoisted(() => ({ current: null as unknown }));
vi.mock('../auth/ApiProvider', () => ({ useApi: () => api.current }));
vi.mock('@clerk/clerk-react', () => ({
  useUser: () => ({ user: { firstName: 'Nimal', username: 'nimal', primaryEmailAddress: { emailAddress: 'n@x.lk' } } }),
  useClerk: () => ({ signOut: vi.fn() }),
  useAuth: () => ({ isLoaded: true, isSignedIn: true }),
}));

const now = '2026-01-15T10:00:00Z';
const collections = [
  { id: 'c1', name: 'Biology', description: 'Grade 11', document_count: 1, created_at: now, updated_at: now },
  { id: 'c2', name: 'Chemistry', description: null, document_count: 0, created_at: now, updated_at: now },
];
const doc = { id: 'd1', collection_id: 'c1', original_filename: 'cells.pdf', size_bytes: 2048, page_count: 10, status: 'ready', error: null, created_at: now, processed_at: now };
const page = <T,>(items: T[]) => ({ items, total: items.length, limit: 20, offset: 0 });
const source = { source_id: 'S1', chunk_id: 'k1', document_id: 'd1', document_filename: 'cells.pdf', page_number: 3, score: 0.8, content: 'Mitochondria make ATP.' };

function setup(path: string) {
  const fake = makeFakeApi();
  let history: unknown[] = [];
  fake.get.mockImplementation(async (url: string) => {
    if (url.endsWith('/chat/history')) return page(history);
    if (url === '/api/v1/collections') return page(collections);
    if (url === '/api/v1/collections/c1') return collections[0];
    if (url === '/api/v1/collections/c1/documents') return page([doc]);
    if (url === '/api/v1/documents/d1') return { ...doc, sha256: 'x', chunk_count: 3, processing_attempts: 1, updated_at: now };
    if (url === '/api/v1/documents/d1/topics') return [{ topic_id: 't1', topic_name: 'Cell energy', section_title: 's', level: 1, start_page: 1, end_page: 2 }];
    if (url === '/api/v1/me') return { id: 'u', clerk_user_id: 'c', created_at: now };
    if (url === '/health/ready') return { status: 'ready', checks: { database: 'ok' } };
    if (url.endsWith('/questions')) return page([]);
    throw new Error(`unexpected GET ${url}`);
  });
  fake.post.mockImplementation(async (url: string) => {
    if (url.endsWith('/chat/ask')) {
      history = [
        { id: 'm1', document_id: 'd1', role: 'user', content: 'What makes ATP?', status: null, note: null, top_score: null, topic_id: null, model: null, sources: [], verification: null, created_at: now },
        { id: 'm2', document_id: 'd1', role: 'assistant', content: 'Mitochondria make ATP [S1].', status: 'answered', note: null, top_score: 0.8, topic_id: null, model: 'm', sources: [source], verification: { citations_valid: true, faithful: true, supported_ratio: 1 }, created_at: now },
      ];
      return {};
    }
    if (url.endsWith('/questions/generate')) {
      return { requested: 1, created: 1, skipped_duplicates: 0, rejected: 0, model: 'm', questions: [{ id: 'q1', collection_id: 'c1', kind: 'mcq', question: 'Which organelle makes ATP?', options: ['Nucleus', 'Mitochondria'], topic_id: null, source: { document_id: 'd1', document_filename: 'cells.pdf', page_number: 3 }, created_at: now }] };
    }
    if (url.endsWith('/attempts')) {
      return { id: 'a1', question_id: 'q1', is_correct: true, score: 1, selected_index: 1, response_text: null, created_at: now, kind: 'mcq', correct_index: 1, correct_answer: 'Mitochondria', explanation: 'They produce ATP.', source: { document_id: 'd1', document_filename: 'cells.pdf', page_number: 3, chunk_id: null, excerpt: 'x' } };
    }
    throw new Error(`unexpected POST ${url}`);
  });
  api.current = fake;
  render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route element={<PageLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="ebooks" element={<EBooksPage />} />
            <Route path="collections/:collectionId" element={<CollectionPage />} />
            <Route path="collections/:collectionId/documents/:documentId" element={<SessionPage />} />
          </Route>
        </Routes>
      </MemoryRouter>
    </ThemeProvider>,
  );
  return fake;
}

describe('StudyMate-style UI smoke tests', () => {
  beforeEach(() => localStorage.clear());

  it('lists collections in the sidebar, offers Create Collection, and searches the dashboard', async () => {
    const user = userEvent.setup();
    setup('/');
    const sidebar = await screen.findByRole('navigation', { name: 'Collections' });
    expect(await within(sidebar).findByText('Biology')).toBeInTheDocument();
    expect(within(sidebar).getByText('Chemistry')).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Create collection' }).length).toBeGreaterThan(0);
    expect(screen.queryByText(/Upload PDF$/)).not.toBeInTheDocument();
    expect(await screen.findByText(/Good day/)).toBeInTheDocument();

    const main = screen.getByRole('main');
    expect(within(main).getByText('Biology')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Search collections'), 'chem');
    expect(within(main).getByText('Chemistry')).toBeInTheDocument();
    expect(within(main).queryByText('Biology')).not.toBeInTheDocument();
  });

  it('opens the create-collection dialog from the sidebar', async () => {
    const user = userEvent.setup();
    setup('/');
    await user.click((await screen.findAllByRole('button', { name: 'Create collection' }))[0]!);
    expect(await screen.findByRole('dialog', { name: 'New collection' })).toBeInTheDocument();
  });

  it('shows the official e-books page', async () => {
    setup('/ebooks');
    expect(await screen.findByRole('heading', { name: 'Official Sri Lankan School E-Books' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Download Official E-Books/ })).toHaveAttribute('href', 'http://www.edupub.gov.lk/BooksDownload.php');
  });

  it('collection page has a document search bar', async () => {
    const user = userEvent.setup();
    setup('/collections/c1');
    expect(await screen.findByText('cells.pdf', { selector: 'p' })).toBeInTheDocument();
    await user.type(screen.getByLabelText('Search documents'), 'zzz');
    await waitFor(() => expect(screen.getByText(/No documents match/)).toBeInTheDocument());
  });

  it('chat: asks a question and renders the answer with a citation and sources', async () => {
    const user = userEvent.setup();
    setup('/collections/c1/documents/d1');
    expect(await screen.findByText(/Ask anything about this document/)).toBeInTheDocument();
    await user.type(screen.getByLabelText('Your question'), 'What makes ATP?');
    await user.click(screen.getByRole('button', { name: 'Send' }));
    expect(await screen.findByText(/Mitochondria make ATP/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Source S1: cells.pdf, page 3/ }));
    expect(await screen.findByText('Mitochondria make ATP.')).toBeInTheDocument();
  });

  it('quiz: generates, answers instantly and reaches the results screen', async () => {
    const user = userEvent.setup();
    setup('/collections/c1/documents/d1');
    await user.click(await screen.findByRole('tab', { name: /Quiz/ }));
    await user.click(await screen.findByRole('button', { name: /Generate Quiz/ }));
    expect(await screen.findByText('Which organelle makes ATP?')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Mitochondria/ }));
    expect(await screen.findByText(/Correct!/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /See Results/ }));
    expect(await screen.findByText(/Perfect Score/)).toBeInTheDocument();
  });
});
