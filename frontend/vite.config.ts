import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    target: 'esnext',
    rollupOptions: {
      output: {
        manualChunks: {
          'maplibre': ['maplibre-gl', 'react-map-gl/maplibre'],
          'deckgl': ['@deck.gl/core', '@deck.gl/layers', '@deck.gl/react'],
          'reactflow': ['@xyflow/react'],
        },
      },
    },
  },
  optimizeDeps: {
    include: [
      '@deck.gl/core',
      '@deck.gl/layers',
      '@deck.gl/react',
      'maplibre-gl',
      'react-map-gl/maplibre',
      '@xyflow/react',
    ],
  },
});
