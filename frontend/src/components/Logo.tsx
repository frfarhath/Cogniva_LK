
import logo from '../assets/logo.png';

/** Cogniva LK logo with a transparent background for light and dark themes. */
export function Logo({ size = 'md' }: { size?: 'md' | 'lg' }) {
  const box =
    size === 'lg'
      ? 'w-16 h-16 rounded-2xl'
      : 'w-12 h-12 rounded-xl';

  return (
    <div
      className={`${box} bg-transparent flex items-center justify-center flex-shrink-0 overflow-hidden`}
    >
      <img
        src={logo}
        alt="Cogniva LK logo"
        className="w-full h-full object-contain"
      />
    </div>
  );
}
