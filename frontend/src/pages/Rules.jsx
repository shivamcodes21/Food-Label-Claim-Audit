import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, BookOpen } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../AppContext'
import Spinner from '../components/Spinner'

export default function Rules() {
  const { t } = useApp()
  const navigate = useNavigate()
  const [rules, setRules] = useState(null)
  useEffect(() => { api.rules().then(setRules).catch(() => setRules([])) }, [])
  if (!rules) return <Spinner full />
  return (
    <div className="narrow">
      <button className="link back" onClick={() => navigate(-1)}><ArrowLeft size={18} /> {t('back')}</button>
      <h1><BookOpen size={22} /> {t('rulesTitle')}</h1>
      <p className="muted">{t('rulesSub')}</p>
      <ul className="list rules">
        {rules.map((r) => (
          <li key={r.ruleId} className="card">
            <strong>{r.title}</strong>
            <p>{r.description}</p>
            <p className="ref">{r.reference}</p>
          </li>
        ))}
      </ul>
    </div>
  )
}
