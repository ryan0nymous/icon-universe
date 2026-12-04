import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    port: parseInt(process.env.PORT) || 8844,
    proxy: {
      '/api': 'http://localhost:8845',
      '/icons': 'http://localhost:8845'
    }
  }
});
