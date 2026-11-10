import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronRight, ImageIcon, ScanBarcode } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../AppContext'
import Spinner from '../components/Spinner'

export function formatDate(iso, lang) {
  return new Date(iso).toLocaleDateString(lang === 'en' ? 'en-IN' : `${lang}-IN`, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

export default function History() {
  const { t, lang } = useApp()
  const [scans, setScans] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => { api.history().then(setScans).catch((e) => setError(e.message)) }, [])

  if (error) return <div className="narrow"><div className="alert alert-error">{error}</div></div>
  if (!scans) return <Spinner full />

  return (
    <div className="narrow">
      <h1>{t('history')}</h1>
      {scans.length === 0 ? (
        <div className="card empty">
          <ScanBarcode size={36} />
          <p>{t('noScans')}</p>
          <Link to="/" className="btn btn-primary">{t('scanFirst')}</Link>
        </div>
      ) : (
        <ul className="list">
          {scans.map((s) => (
            <li key={s.id}>
              <Link to={`/result/${s.id}`} className="list-item">
                {s.imageUrl ? <img src={s.imageUrl} alt="" className="thumb" onError={(e) => { e.currentTarget.style.visibility = 'hidden' }} /> : <div className="thumb placeholder">{s.method === 'label' ? <ImageIcon size={18} /> : <ScanBarcode size={18} />}</div>}
                <div className="grow">
                  <strong>{s.productName || 'Unknown product'}</strong>
                  <span className="muted small">{[s.brand, formatDate(s.createdAt, lang)].filter(Boolean).join(' · ')}</span>
                </div>
                <span className={`pill pill-verdict-${s.verdict}`}>{s.score ?? '–'}</span>
                <ChevronRight size={18} className="muted" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
