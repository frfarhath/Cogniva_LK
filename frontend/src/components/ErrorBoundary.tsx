import { Component, type ErrorInfo, type ReactNode } from 'react';
import { Button } from './ui/Button';
import { Card } from './ui/Card';

interface State { failed: boolean }

/** Last line of defence: shows a calm message instead of a blank page. Details go to the console only. */
export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { failed: false };
  static getDerivedStateFromError(): State {
    return { failed: true };
  }
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Unhandled UI error', error, info.componentStack);
  }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="page-center">
        <Card title="Something went wrong">
          <p>The page hit an unexpected problem. Your data is safe.</p>
          <Button variant="primary" onClick={() => window.location.assign('/')}>Back to the dashboard</Button>
        </Card>
      </div>
    );
  }
}
