import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `rounded-md px-3 py-1.5 text-sm transition-colors ${
    isActive
      ? 'bg-accent/10 font-medium text-accent'
      : 'text-muted hover:bg-panel hover:text-ink'
  }`

const links = [
  { to: '/', label: 'New experiment', end: true },
  { to: '/experiments', label: 'Experiments', end: false },
]

export function Navbar() {
  const [open, setOpen] = useState(false)

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-panel/95 backdrop-blur print:hidden">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-accent focus:px-3 focus:py-2 focus:font-semibold focus:text-bg"
      >
        Skip to content
      </a>
      <nav aria-label="Main" className="mx-auto flex max-w-7xl items-center gap-2 px-4 py-3 md:px-6">
        <Link to="/" className="mr-4 flex items-center gap-2 font-semibold tracking-tight" aria-label="Contagion Lab home">
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-accent/15 text-accent" aria-hidden="true">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
              <circle cx="3" cy="8" r="2" fill="currentColor" />
              <circle cx="8" cy="3" r="2" fill="currentColor" />
              <circle cx="8" cy="13" r="2" fill="currentColor" />
              <circle cx="13" cy="8" r="2" fill="currentColor" />
              <path d="M4.5 7 6.5 4.5M4.5 9l2 2.5M9.5 4.5 11.5 7M9.5 11.5 11.5 9" stroke="currentColor" strokeWidth="1" />
            </svg>
          </span>
          Contagion Lab
        </Link>

        <div className="hidden items-center gap-1 md:flex">
          {links.map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end} className={linkClass}>
              {l.label}
            </NavLink>
          ))}
        </div>

        <button
          type="button"
          className="ml-auto rounded-md border border-line px-3 py-1.5 text-sm text-muted hover:border-accent hover:text-ink md:hidden"
          aria-expanded={open}
          aria-controls="mobile-nav"
          aria-label={open ? 'Close menu' : 'Open menu'}
          onClick={() => setOpen((v) => !v)}
        >
          {open ? 'Close' : 'Menu'}
        </button>
      </nav>

      {open && (
        <div id="mobile-nav" className="border-t border-line px-4 py-2 md:hidden">
          {links.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.end}
              className={({ isActive }) =>
                `block rounded-md px-3 py-2 text-sm ${
                  isActive ? 'bg-accent/10 font-medium text-accent' : 'text-muted hover:text-ink'
                }`
              }
              onClick={() => setOpen(false)}
            >
              {l.label}
            </NavLink>
          ))}
        </div>
      )}
    </header>
  )
}
