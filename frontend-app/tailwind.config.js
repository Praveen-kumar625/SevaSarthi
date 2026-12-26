/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ivory: '#f7f1e3',
        paper: '#fffdf7',
        navy: '#10243e',
        gold: '#c9a227',
        goldsoft: '#e8cf7a',
        muted: '#5b6572',
        line: '#e5dcc4',
      },
      fontFamily: {
        sans: [
          'system-ui', '-apple-system', 'Segoe UI', 'Roboto',
          'Noto Sans Devanagari', 'sans-serif',
        ],
      },
      minHeight: { touch: '48px' },
      minWidth: { touch: '48px' },
    },
  },
  plugins: [],
};
