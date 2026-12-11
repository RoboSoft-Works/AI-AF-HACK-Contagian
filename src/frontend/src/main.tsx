import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, NavLink, Route, Routes } from 'react-router-dom'
import './index.css'
import { Builder } from './pages/Builder'
import { Compare } from './pages/Compare'
import { Experiments } from './pages/Experiments'
import { Inspector } from './pages/Inspector'
import { Live } from './pages/Live'
import { Report } from './pages/Report'

const queryClient = new QueryClient()

const navClass = ({ isActive }: { isActive: boolean }) => (isActive ? 'text-accent' : 'text-muted hover:text-ink')

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <nav className="flex items-center gap-6 border-b border-line bg-panel px-6 py-3 print:hidden">
          <Link to="/" className="font-semibold">Contagion Lab</Link>
          <NavLink to="/" end className={navClass}>New experiment</NavLink>
          <NavLink to="/experiments" className={navClass}>Experiments</NavLink>
        </nav>
        <main className="mx-auto max-w-7xl p-4 md:p-6">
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
