// Side-by-side comparison of two scans from the user's history.
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Trophy } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../AppContext'
import Spinner from '../components/Spinner'
import { ScoreRing } from './Result'

// [label, how to read the value, which direction is better]
const ROWS = [
  ['Energy (kcal)', (r) => r.nutrition100?.energyKcal, 'low'],
  ['Sugar (g)', (r) => r.nutrition100?.sugarsG, 'low'],
  ['Saturated fat (g)', (r) => r.nutrition100?.saturatedFatG, 'low'],
  ['Sodium (mg)', (r) => r.nutrition100?.sodiumMg, 'low'],
  ['Protein (g)', (r) => r.nutrition100?.proteinG, 'high'],
  ['Fibre (g)', (r) => r.nutrition100?.fibreG, 'high'],
]

function better(a, b, dir) {
  if (a == null || b == null || a === b) return [false, false]
  const aWins = dir === 'low' ? a < b : a > b
  return [aWins, !aWins]
}

export default function Compare() {
  const { t } = useApp()
  const [params] = useSearchParams()
  const [scans, setScans] = useState(null)
  const [ids, setIds] = useState([params.get('a') || '', ''])
  const [reports, setReports] = useState([null, null])

  useEffect(() => { api.history().then(setScans).catch(() => setScans([])) }, [])
  useEffect(() => {
    ids.forEach((id, i) => {
      if (!id) return setReports((r) => Object.assign([...r], { [i]: null }))
      api.report(id).then((rep) => setReports((r) => Object.assign([...r], { [i]: rep }))).catch(() => {})
    })
  }, [ids])

  if (!scans) return <Spinner full />
  if (scans.length < 2) return (
    <div className="narrow"><h1>{t('compareTitle')}</h1><div className="card empty"><p>{t('needTwo')}</p><Link to="/" className="btn btn-primary">{t('scan')}</Link></div></div>
  )

  const [a, b] = reports
  const per = (a || b)?.product.isLiquid ? '100 ml' : '100 g'
  let winner = null
  if (a && b && a.score != null && b.score != null && a.score !== b.score) winner = a.score > b.score ? 0 : 1

  return (
    <div className="narrow">
      <h1>{t('compareTitle')}</h1>
      <p className="muted">{t('compareSub')}</p>

      <div className="compare-pickers">
        {[0, 1].map((i) => (
          <select key={i} value={ids[i]} onChange={(e) => setIds(Object.assign([...ids], { [i]: e.target.value }))}>
            <option value="">{t('pickProduct')}</option>
            {scans.map((s) => <option key={s.id} value={s.id} disabled={s.id === ids[1 - i]}>{s.productName || 'Unknown'} ({s.score ?? '–'})</option>)}
          </select>
        ))}
      </div>

      {a && b && (
        <div className="card compare">
          <div className="compare-heads">
            {[a, b].map((r, i) => (
              <Link key={i} to={`/result/${r.id}`} className={`compare-head ${winner === i ? 'winner' : ''}`}>
                <ScoreRing score={r.score} level={r.verdict.level} size={72} />
                <strong>{r.product.name}</strong>
                <span className="muted small">{t(`verdict_${r.verdict.level}`)}</span>
                {winner === i && <span className="badge badge-verified"><Trophy size={14} /> {t('better')}</span>}
              </Link>
            ))}
          </div>
          <table className="compare-table">
            <thead><tr><th>per {per}</th><th>A</th><th>B</th></tr></thead>
            <tbody>
              {ROWS.map(([label, get, dir]) => {
                const [va, vb] = [get(a), get(b)]
                const [wa, wb] = better(va, vb, dir)
                return (
                  <tr key={label}>
                    <td>{label}</td>
                    <td className={wa ? 'win' : ''}>{va ?? '–'}</td>
                    <td className={wb ? 'win' : ''}>{vb ?? '–'}</td>
                  </tr>
                )
              })}
              <tr>
                <td>{t('misleadingClaims')}</td>
                {[a, b].map((r, i) => <td key={i} className={better(a.claimsSummary.misleading, b.claimsSummary.misleading, 'low')[i] ? 'win' : ''}>{r.claimsSummary.misleading}</td>)}
              </tr>
              <tr>
                <td>{t('allergens')}</td>
                {[a, b].map((r, i) => <td key={i} className="small">{r.allergens.join(', ') || '–'}</td>)}
              </tr>
            </tbody>
          </table>
          {a.product.isLiquid !== b.product.isLiquid && <p className="muted small">Note: one is a drink (per 100 ml) and one is a food (per 100 g).</p>}
        </div>
      )}
    </div>
  )
}
