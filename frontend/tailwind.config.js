/** @type {import('tailwindcss').Config} */
// Colours are NOT hard-coded here: they come from CSS variables in src/styles/theme.css,
// so changing the brand palette only ever means editing that one file.
const channel = (name) => `rgb(var(${name}) / <alpha-value>)`;

export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Sora"', '"Noto Sans Sinhala"', '"Noto Sans Tamil"', 'sans-serif'],
        body: ['"DM Sans"', '"Noto Sans Sinhala"', '"Noto Sans Tamil"', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      colors: {
        brand: {
          50: channel('--brand-50'),
          100: channel('--brand-100'),
          300: channel('--brand-300'),
          400: channel('--brand-400'),
          500: channel('--brand-500'),
          600: channel('--brand-600'),
          700: channel('--brand-700'),
        },
        surface: {
          light: channel('--surface-light'),
          card: channel('--surface-card'),
          dark: channel('--surface-dark'),
          darkcard: channel('--surface-darkcard'),
        },
      },
      boxShadow: {
        neu: '6px 6px 16px rgb(var(--neu-light-dark)), -6px -6px 16px rgb(var(--neu-light-light))',
        'neu-inset': 'inset 4px 4px 10px rgb(var(--neu-light-dark)), inset -4px -4px 10px rgb(var(--neu-light-light))',
        'neu-dark': '6px 6px 16px rgb(var(--neu-dark-dark)), -6px -6px 16px rgb(var(--neu-dark-light))',
        glass: '0 8px 32px rgb(var(--brand-500) / 0.15)',
        glow: '0 0 24px rgb(var(--brand-500) / 0.4)',
        pop: '0 8px 32px rgb(var(--shadow-pop) / 0.18)',
      },
      backgroundImage: {
        'brand-gradient':
          'linear-gradient(135deg, rgb(var(--brand-start)) 0%, rgb(var(--brand-mid)) 50%, rgb(var(--brand-end)) 100%)',
      },
      keyframes: {
        shimmer: {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
      },
      animation: { shimmer: 'shimmer 1.5s infinite' },
    },
  },
  plugins: [],
};
