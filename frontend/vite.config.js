import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Configuration Vite : le plugin React active le JSX et le rafraîchissement à chaud.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
  },
})
