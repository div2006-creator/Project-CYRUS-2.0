/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        forensic: {
          canvas: '#f8f9fb',
          surface: '#ffffff',
          subtle: '#f1f5f9',
          navy: '#0f172a',
          slate: '#475569',
          muted: '#64748b',
          border: '#e2e8f0',
          primary: '#1d4ed8',
          primaryHover: '#1e40af',
          cyan: '#0891b2',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
};
