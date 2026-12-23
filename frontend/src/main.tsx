import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ApiError } from './lib/api'
import { languageReady } from './lib/language'
import App from './App'
import './lib/appearance'
import './styles/global.css'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (failureCount, error) => {
        // Auth and not-found failures are never transient.
        if (error instanceof ApiError && (error.status === 401 || error.status === 403 || error.status === 404)) {
          return false
        }
        return failureCount < 2
      },
    },
  },
})

// Nothing is drawn in English first: see language.ts.
void languageReady.then(() =>
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </StrictMode>,
  ),
)
