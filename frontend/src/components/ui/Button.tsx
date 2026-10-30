//frontend/src/components/ui/Button.tsx
import { forwardRef, type ButtonHTMLAttributes } from 'react';
import './ui.css';

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'danger';
}

export const Button = forwardRef<HTMLButtonElement, Props>(function Button(
  { variant = 'secondary', className = '', type = 'button', ...rest },
  ref,
) {
  return <button ref={ref} type={type} className={`btn btn--${variant} ${className}`.trim()} {...rest} />;
});