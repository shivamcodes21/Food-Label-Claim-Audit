// Top bar (logo, language) + navigation. On phones the navigation moves to a bottom tab bar.
import { NavLink, Link } from 'react-router-dom'
import { ScanBarcode, History, GitCompareArrows, User } from 'lucide-react'
import { useApp } from '../AppContext'
import { LANGUAGES } from '../i18n'

const NAV = [
  { to: '/', key: 'scan', icon: ScanBarcode },
  { to: '/history', key: 'history', icon: History },
  { to: '/compare', key: 'compare', icon: GitCompareArrows },
  { to: '/profile', key: 'profile', icon: User },
]

export function LanguageSwitch() {
  const { lang, setLang } = useApp()
  return (
    <div className="lang-switch" role="group" aria-label="Language">
      {LANGUAGES.map((l) => (
        <button key={l.code} className={lang === l.code ? 'active' : ''} onClick={() => setLang(l.code)} title={l.label}>
          {l.short}
        </button>
      ))}
    </div>
  )
}

export default function Layout({ children }) {
  const { t } = useApp()
  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">
          <img src="/favicon.svg" alt="" width="28" height="28" />
          <span>{t('appName')}</span>
        </Link>
        <nav className="nav-desktop">
          {NAV.map(({ to, key, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === '/'}>
              <Icon size={18} /> {t(key)}
            </NavLink>
          ))}
        </nav>
        <LanguageSwitch />
      </header>

      <main className="page">{children}</main>

      <nav className="nav-mobile">
        {NAV.map(({ to, key, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === '/'}>
            <Icon size={22} />
            <span>{t(key)}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
