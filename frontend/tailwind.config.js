/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        onc: '#B41E1E',
        pcm: '#003366',
        bh: '#6A5ACD',
        immuno: '#FF6347',
        targeted: '#20B2AA',
        chemo: '#4169E1',
      },
    },
  },
  plugins: [],
};
