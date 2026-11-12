//frontend/src/components/Logo.tsx
import logo from '../assets/logo.png';

/** Cogniva LK logo. Replace src/assets/logo.png (and public/logo.png for the tab icon) to change it everywhere. */
export function Logo({ size = 'md' }: { size?: 'md' | 'lg' }) {
  const box = size === 'lg' ? 'w-14 h-14 rounded-2xl' : 'w-9 h-9 rounded-xl';
  return (
    <div className={`${box} bg-white border border-slate-200 dark:border-slate-700 flex items-center justify-center shadow-glow overflow-hidden flex-shrink-0`}>
      <img src={logo} alt="Cogniva LK logo" className="w-full h-full object-contain p-1" />
    </div>
  );
}
