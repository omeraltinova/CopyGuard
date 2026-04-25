import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./app/**/*.{ts,tsx}', './components/**/*.{ts,tsx}', './lib/**/*.{ts,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        ink: '#1d1b16',
        paper: '#f4efe4',
        parchment: '#ebe1cc',
        ember: '#b8542f',
        moss: '#566246',
        brass: '#c89b3c',
        surface: {
          DEFAULT: '#f4efe4',
          dark: '#1a1814',
        },
        panel: {
          DEFAULT: '#ebe1cc',
          dark: '#252320',
        },
        border: {
          DEFAULT: 'rgba(29, 27, 22, 0.15)',
          dark: 'rgba(235, 225, 204, 0.12)',
        },
        text: {
          primary: '#1d1b16',
          'primary-dark': '#e8e2d4',
          muted: 'rgba(29, 27, 22, 0.6)',
          'muted-dark': 'rgba(232, 226, 212, 0.5)',
        },
      },
      fontFamily: {
        sans: ['var(--font-sans)', 'serif'],
      },
      boxShadow: {
        ledger: '0 24px 80px rgba(44, 34, 20, 0.16)',
      },
    },
  },
  plugins: [],
};

export default config;
