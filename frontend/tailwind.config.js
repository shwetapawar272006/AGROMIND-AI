/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        forest: {
          DEFAULT: '#14452F',
          dark: '#0E3322',
          light: '#1E5B3F',
        },
        leaf: {
          DEFAULT: '#2E7D32',
          bright: '#4CAF50',
          soft: '#E8F3EC',
        },
        warm: {
          DEFAULT: '#FAF9F5',
          card: '#FFFFFF',
          border: '#E4E2D8',
        },
        gold: {
          DEFAULT: '#D99B26',
          light: '#FBF2DC',
        },
        charcoal: '#1C2420',
      },
      fontFamily: {
        display: ['Outfit', 'system-ui', 'sans-serif'],
        sans: ['Plus Jakarta Sans', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
