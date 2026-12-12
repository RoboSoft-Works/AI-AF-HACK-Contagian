import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import './index.css'
import { Navbar } from './components/Navbar'
import { Builder } from './pages/Builder'
import { Compare } from './pages/Compare'
import { Experiments } from './pages/Experiments'
import { Inspector } from './pages/Inspector'
import { Live } from './pages/Live'
import { Report } from './pages/Report'

const queryClient = new QueryClient()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Navbar />
        <main id="main" className="mx-auto max-w-7xl p-4 md:p-6" tabIndex={-1}>
          <Routes>
            <Route path="/" element={<Builder />} />
            <Route path="/experiments" element={<Experiments />} />
            <Route path="/experiments/:experimentId" element={<Compare />} />
            <Route path="/experiments/:experimentId/report" element={<Report />} />
            <Route path="/runs/:runId" element={<Live />} />
            <Route path="/runs/:runId/inspect" element={<Inspector />} />
            <Route path="*" element={<p className="text-muted">Page not found.</p>} />
          </Routes>
        </main>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
