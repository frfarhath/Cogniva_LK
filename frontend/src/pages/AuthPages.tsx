//frontend/src/pages/AuthPages.tsx
import { SignIn, SignUp } from '@clerk/clerk-react';
import { ThemeToggle } from '../theme/ThemeToggle';
import '../layout/shell.css';

export function SignInPage() {
  return (
    <div className="page-center">
      <div className="page-center__stack">
        <ThemeToggle />
        <SignIn routing="path" path="/sign-in" signUpUrl="/sign-up" forceRedirectUrl="/" />
      </div>
    </div>
  );
}

export function SignUpPage() {
  return (
    <div className="page-center">
      <div className="page-center__stack">
        <ThemeToggle />
        <SignUp routing="path" path="/sign-up" signInUrl="/sign-in" forceRedirectUrl="/" />
      </div>
    </div>
  );
}
