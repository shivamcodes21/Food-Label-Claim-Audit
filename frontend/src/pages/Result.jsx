// The result of one scan: verdict + quick take first, details below.
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft, Ban, ChevronDown, CircleCheck, CircleHelp, CircleX, FileDown, GitCompareArrows, Info,
  Megaphone, MessageCircle, ScanBarcode, ShieldAlert, Sparkles, Trash2, TriangleAlert,
} from 'lucide-react'
import { api } from '../api'
import { useApp } from '../AppContext'
import Spinner from '../components/Spinner'
import AskAI from '../components/AskAI'

const CLAIM_ICON = { verified: CircleCheck, misleading: CircleX, unverified: CircleHelp, marketing: Megaphone }

export function ScoreRing({ score, level, size = 96 }) {
  const r = 42
  const c = 2 * Math.PI * r
  const pct = score == null ? 0 : score / 100
  return (
    <div className={`ring ring-${level}`} style={{ width: size, height: size }}>
      <svg viewBox="0 0 100 100">
        <circle cx="50" cy="50" r={r} className="ring-bg" />
        <circle cx="50" cy="50" r={r} className="ring-fg" strokeDasharray={c} strokeDashoffset={c * (1 - pct)} />
      </svg>
      <span>{score ?? '–'}</span>
    </div>
  )
}

function Section({ title, count, children, defaultOpen = true }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <section className="card section">
      <button className="section-head" onClick={() => setOpen(!open)} aria-expanded={open}>
        <h2>{title}{count != null && <span className="count">{count}</span>}</h2>
        <ChevronDown size={20} className={open ? 'rot' : ''} />
      </button>
      {open && <div className="section-body">{children}</div>}
    </section>
  )
}

function ClaimRow({ claim }) {
  const { t } = useApp()
  const [open, setOpen] = useState(false)
  const Icon = CLAIM_ICON[claim.status]
  return (
    <li className={`claim claim-${claim.status}`}>
      <button className="claim-main" onClick={() => setOpen(!open)} aria-expanded={open}>
        <Icon size={20} className="claim-icon" />
        <div>
          <div className="claim-top">
            <strong>“{claim.claim}”</strong>
            <span className={`badge badge-${claim.status}`}>{t(`status_${claim.status}`)}</span>
          </div>
          <p>{claim.plain}</p>
        </div>
      </button>
      {open && (claim.detail || claim.reference) && (
        <div className="claim-detail">
          {claim.detail && <p>{claim.detail}</p>}
          {claim.reference && <p className="ref">{claim.reference}</p>}
        </div>
      )}
    </li>
  )
}

export default function Result() {
  const { id } = useParams()
  const { t } = useApp()
  const navigate = useNavigate()
  const [report, setReport] = useState(null)
  const [error, setError] = useState('')
  const [askOpen, setAskOpen] = useState(false)
  const [showAllIngredients, setShowAllIngredients] = useState(false)
  const [busy, setBusy] = useState(false)
  const [imgFailed, setImgFailed] = useState(false)

  useEffect(() => {
    setReport(null)
    api.report(id).then(setReport).catch((e) => setError(e.message))
  }, [id])

  if (error) return <div className="narrow"><div className="alert alert-error">{error}</div><Link to="/" className="btn btn-ghost">{t('back')}</Link></div>
  if (!report) return <Spinner full />

  const { product, verdict, quickTake } = report
  const per = product.isLiquid ? '100 ml' : '100 g'
  const critical = report.warnings.filter((w) => w.level === 'critical')
  const others = report.warnings.filter((w) => w.level !== 'critical')
  const sb = report.scoreBreakdown || {}

  const remove = async () => {
    if (!window.confirm(t('deleteConfirm'))) return
    await api.deleteScan(report.id)
    navigate('/history')
  }

  const openAlternative = async (barcode) => {
    setBusy(true)
    try {
      const r = await api.scanBarcode(barcode)
      navigate(`/result/${r.id}`)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="narrow result">
      <button className="link back" onClick={() => navigate(-1)}><ArrowLeft size={18} /> {t('back')}</button>

      {/* Product */}
      <div className="product-head">
        {product.imageUrl && !imgFailed
          ? <img src={product.imageUrl} alt="" className="product-img" onError={() => setImgFailed(true)} />
          : <div className="product-img placeholder"><ScanBarcode /></div>}
        <div>
          <h1>{product.name || 'Unknown product'}</h1>
          <p className="muted">{[product.brand, product.barcode].filter(Boolean).join(' · ')}</p>
        </div>
      </div>

      {/* Personal red alerts come first */}
      {critical.map((w, i) => (
        <div key={i} className="alert alert-critical"><Ban size={20} /><div><strong>{w.title}</strong><br />{w.detail}</div></div>
      ))}

      {/* Verdict + quick take */}
      <section className={`card verdict verdict-${verdict.level}`}>
        <div className="verdict-top">
          <ScoreRing score={report.score} level={verdict.level} />
          <div>
            <div className="verdict-label">{t(`verdict_${verdict.level}`)}</div>
            {report.score != null && <div className="muted small">{t('outOf100').replace('{n}', report.score)}</div>}
          </div>
        </div>
        <div className="quicktake">
          <h3><Sparkles size={16} /> {t('quickTake')}</h3>
          <p className="headline">{quickTake.headline}</p>
          <ul>{quickTake.points.map((p, i) => <li key={i}>{p}</li>)}</ul>
          {quickTake.tip && <p className="tip">💡 {quickTake.tip}</p>}
          <p className="by">{quickTake.by === 'ai' ? t('byAI') : t('byRules')}</p>
        </div>
        {report.score == null && <p className="muted small">{t('notEnoughNutrition')}</p>}
        <div className="actions">
          <button className="btn btn-primary" onClick={() => setAskOpen(true)}><MessageCircle size={18} /> {t('askAI')}</button>
          <button className="btn btn-ghost" onClick={() => api.downloadPdf(report.id, `audit_${report.id}.pdf`)}><FileDown size={18} /> {t('downloadPdf')}</button>
          <Link className="btn btn-ghost" to={`/compare?a=${report.id}`}><GitCompareArrows size={18} /> {t('compare')}</Link>
        </div>
      </section>

      {/* Claims */}
      <Section title={t('claimsOnPack')} count={report.claims.length}>
        {report.claims.length ? (
          <ul className="claims">{report.claims.map((c, i) => <ClaimRow key={i} claim={c} />)}</ul>
        ) : <p className="muted">{t('noClaims')}</p>}
      </Section>

      {/* Warnings */}
      {others.length > 0 && (
        <Section title={t('watchOut')} count={others.length}>
          <ul className="warnings">
            {others.map((w, i) => (
              <li key={i} className={`warn warn-${w.level}`}>
                {w.level === 'high' ? <ShieldAlert size={18} /> : <TriangleAlert size={18} />}
                <div><strong>{w.title}</strong><span>{w.detail}</span></div>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {/* Nutrition */}
      {report.nutrition.length > 0 && (
        <Section title={`${t('nutritionPer')} ${per}`}>
          <table className="nutrition">
            <tbody>
              {report.nutrition.map((n) => (
                <tr key={n.key}>
                  <td>{n.label}</td>
                  <td className="num">{n.value} {n.unit}</td>
                  <td>{n.level && <span className={`pill pill-${n.level}`}>{t(`level_${n.level}`)}</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {report.servingNote && <p className="note"><Info size={16} /> {report.servingNote}</p>}
        </Section>
      )}

      {/* Ingredients, allergens, additives */}
      <Section title={t('ingredients')} defaultOpen={false}>
        <div className="kv">
          <span>{t('allergens')}</span>
          <div className="chips">{report.allergens.length ? report.allergens.map((a) => <span key={a} className="chip chip-static chip-warn">{a}</span>) : <span className="muted">{t('none')}</span>}</div>
        </div>
        <div className="kv">
          <span>{t('dietLabel')}</span>
          <div><span className={`diet diet-${report.diet}`} />{t(`diet_${report.diet}`)}</div>
        </div>
        {report.additives.length > 0 && (
          <div className="kv kv-block">
            <span>{t('additives')}</span>
            <ul className="additives">
              {report.additives.map((a) => (
                <li key={a.code}>
                  <span className={`dot dot-${a.risk}`} title={t(`risk_${a.risk}`)} />
                  <strong>{a.code}</strong> {a.name} <span className="muted">· {a.function}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        {report.ingredients.length > 0 && (
          <p className="ingredients">
            {(showAllIngredients ? report.ingredients : report.ingredients.slice(0, 8)).join(', ')}
            {report.ingredients.length > 8 && (
              <button className="link" onClick={() => setShowAllIngredients(!showAllIngredients)}>
                {' '}{showAllIngredients ? t('showLess') : `… ${t('showAll')}`}
              </button>
            )}
          </p>
        )}
      </Section>

      {/* Alternatives */}
      {report.alternatives.length > 0 && (
        <Section title={t('healthierPicks')}>
          <ul className="alts">
            {report.alternatives.map((a) => (
              <li key={a.barcode}>
                <button onClick={() => openAlternative(a.barcode)} disabled={busy}>
                  <span><strong>{a.name}</strong><span className="muted"> · {a.brand}</span></span>
                  <span className="pill pill-score">{a.score}</span>
                </button>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {/* How the score works */}
      {report.score != null && (
        <Section title={t('howScore')} defaultOpen={false}>
          <ol className="explain">
            <li>Health score from nutrition per {per} ({sb.method}): <strong>{sb.health}</strong></li>
            {sb.cap != null && <li>Capped at <strong>{sb.cap}</strong> because of {sb.redLights ? `${sb.redLights} “high” nutrient(s)` : 'high sugar for a drink'}</li>}
            {sb.claimPenalty > 0 && <li>Minus <strong>{sb.claimPenalty}</strong> for misleading claims</li>}
            <li>Final score: <strong>{report.score}</strong> → {verdict.label}</li>
          </ol>
          <p className="muted small">65+ Good choice · 45–64 Okay in moderation · under 45 Think twice. A clash with your allergies or diet always shows “Not for you”.</p>
        </Section>
      )}

      {report.images?.length > 0 && (
        <Section title={t('labelPhotos')} defaultOpen={false}>
          <div className="photo-grid">{report.images.map((src) => <a key={src} href={src} target="_blank" rel="noreferrer" className="photo"><img src={src} alt="" /></a>)}</div>
        </Section>
      )}

      <p className="muted small source">{t('source')}: {product.source}{product.sourceUrl && <> · <a href={product.sourceUrl} target="_blank" rel="noreferrer">link</a></>}</p>

      <div className="row end">
        <button className="btn btn-ghost btn-danger" onClick={remove}><Trash2 size={18} /> {t('delete')}</button>
        <Link to="/" className="btn btn-dark"><ScanBarcode size={18} /> {t('scanAnother')}</Link>
      </div>

      {askOpen && <AskAI report={report} onClose={() => setAskOpen(false)} />}
    </div>
  )
}
