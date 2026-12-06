import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      colors: {
        ink: { DEFAULT: '#0B1F3A', 700: '#24364F', 500: '#5B6B7F', 400: '#76859A', 300: '#A3AFBF' },
        canvas: '#F5F7FA',
        line: { DEFAULT: '#E3E8EF', strong: '#CBD5E1' },
        brand: { DEFAULT: '#0F766E', hover: '#115E59', tint: '#E6F4F1', ring: '#5EBAB0' },
        cat: {
          pothole: '#DC2626',
          longitudinal: '#D97706',
          transverse: '#2563EB',
          alligator: '#7C3AED',
          other: '#475569',
        },
      },
      boxShadow: {
        card: '0 1px 2px rgba(11,31,58,0.04), 0 1px 3px rgba(11,31,58,0.04)',
        pop: '0 8px 24px rgba(11,31,58,0.12), 0 2px 6px rgba(11,31,58,0.06)',
      },
      fontSize: { '2xs': ['0.6875rem', '1rem'] },
    },
  },
  plugins: [],
} satisfies Config
