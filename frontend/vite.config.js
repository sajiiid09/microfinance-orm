import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  envDir: process.env.MF_ORM_VITE_ENV_DIR ?? ".",
  server: {
    host: '127.0.0.1',
    strictPort: true,
    proxy: { '/api': `http://127.0.0.1:${process.env.MF_ORM_API_PORT ?? '8000'}` },
  },
});
