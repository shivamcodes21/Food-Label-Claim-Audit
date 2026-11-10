// Home page: check a product by barcode (camera / typed / photo) or by label photos.
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Barcode, ImagePlus, PackageSearch, Search, Sparkles, Upload, X } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../AppContext'
import BarcodeScanner, { checksumOk, decodeImageFile } from '../components/BarcodeScanner'
import Spinner from '../components/Spinner'

const MAX_PHOTOS = 4

export default function Scan() {
  const { t } = useApp()
  const navigate = useNavigate()
  const [tab, setTab] = useState('barcode')       // 'barcode' | 'photos'
  const [busy, setBusy] = useState('')            // text shown while working
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(null)  // barcode we couldn't find
  const [typed, setTyped] = useState('')
  const [samples, setSamples] = useState([])
  const [photos, setPhotos] = useState([])        // [{file, url}]
  const [labelBarcode, setLabelBarcode] = useState('')
  const [step, setStep] = useState(0)

  useEffect(() => { api.samples().then(setSamples).catch(() => {}) }, [])
  useEffect(() => () => photos.forEach((p) => URL.revokeObjectURL(p.url)), [])   // free photo previews

  const checkBarcode = async (code) => {
    code = String(code).replace(/\D/g, '')
    setError('')
    setNotFound(null)
    setBusy(t('lookingUp'))
    try {
      const report = await api.scanBarcode(code)
      navigate(`/result/${report.id}`)
    } catch (err) {
      if (err.status === 404) setNotFound(code)
      else setError(err.message)
    } finally {
      setBusy('')
    }
  }

  const onBarcodePhoto = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setError('')
    setBusy(t('lookingUp'))
    try {
      let code = await decodeImageFile(file).catch(() => null)          // try in the browser first
      if (!code) code = (await api.readBarcode(file)).barcode            // then let the server try (OpenCV)
      if (code) await checkBarcode(code)
      else setError(t('noBarcodeInPhoto'))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy('')
    }
  }

  const goToPhotos = () => {
    setLabelBarcode(notFound || '')
    setNotFound(null)
    setTab('photos')
  }

  const addPhotos = (e) => {
    const files = Array.from(e.target.files || []).filter((f) => f.type.startsWith('image/'))
    e.target.value = ''
    setPhotos((prev) => [...prev, ...files.map((file) => ({ file, url: URL.createObjectURL(file) }))].slice(0, MAX_PHOTOS))
  }

  const removePhoto = (i) => setPhotos((prev) => prev.filter((p, j) => { if (j === i) URL.revokeObjectURL(p.url); return j !== i }))

  const checkPhotos = async () => {
    setError('')
    setStep(1)
    const timers = [2500, 9000, 16000].map((ms, i) => setTimeout(() => setStep(i + 2), ms))
    try {
      const report = await api.scanLabel(photos.map((p) => p.file), labelBarcode)
      navigate(`/result/${report.id}`)
    } catch (err) {
      setError(err.message)
    } finally {
      timers.forEach(clearTimeout)
      setStep(0)
    }
  }

  return (
    <div className="narrow">
      <h1>{t('checkProduct')}</h1>
      <p className="muted">{t('checkProductSub')}</p>

      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'barcode'} className={tab === 'barcode' ? 'active' : ''} onClick={() => setTab('barcode')}>
          <Barcode size={18} /> {t('tabBarcode')}
        </button>
        <button role="tab" aria-selected={tab === 'photos'} className={tab === 'photos' ? 'active' : ''} onClick={() => setTab('photos')}>
          <ImagePlus size={18} /> {t('tabPhotos')}
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {tab === 'barcode' && (
        <section className="stack">
          <BarcodeScanner onDetected={checkBarcode} disabled={Boolean(busy)} />

          {busy && <Spinner label={busy} />}

          {notFound && (
            <div className="card notfound">
              <PackageSearch size={28} />
              <div>
                <strong>{t('notFoundTitle')}</strong> <span className="muted">({notFound})</span>
                <p>{t('notFoundBody')}</p>
                <button className="btn btn-primary" onClick={goToPhotos}><ImagePlus size={18} /> {t('takeLabelPhotos')}</button>
              </div>
            </div>
          )}

          <form className="row" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) checkBarcode(typed) }}>
            <input inputMode="numeric" placeholder={t('orTypeNumber')} value={typed} onChange={(e) => setTyped(e.target.value)}
              aria-label={t('orTypeNumber')} className={typed && /^\d{8,14}$/.test(typed) && !checksumOk(typed) ? 'warn' : ''} />
            <button className="btn btn-dark" disabled={Boolean(busy) || !typed.trim()}><Search size={18} /> {t('check')}</button>
          </form>

          <label className="btn btn-ghost upload-btn">
            <Upload size={18} /> {t('uploadBarcodePhoto')}
            <input type="file" accept="image/*" onChange={onBarcodePhoto} hidden />
          </label>

          {samples.length > 0 && (
            <div className="samples">
              <p className="muted small">{t('trySample')}</p>
              <div className="chips">
                {samples.map((s) => (
                  <button key={s.barcode} className="chip" onClick={() => checkBarcode(s.barcode)} disabled={Boolean(busy)}>{s.name}</button>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {tab === 'photos' && (
        <section className="stack">
          <p className="muted">{t('photosHelp')}</p>
          <div className="photo-grid">
            {photos.map((p, i) => (
              <div key={p.url} className="photo">
                <img src={p.url} alt="" />
                <button className="photo-remove" onClick={() => removePhoto(i)} aria-label="Remove"><X size={16} /></button>
              </div>
            ))}
            {photos.length < MAX_PHOTOS && (
              <label className="photo photo-add">
                <ImagePlus size={28} />
                <span>{t('addPhoto')}</span>
                <input type="file" accept="image/*" multiple onChange={addPhotos} hidden />
              </label>
            )}
          </div>

          {labelBarcode && (
            <div className="chip chip-static">
              <Barcode size={14} /> {t('barcodeAttached')}: {labelBarcode}
              <button className="link" onClick={() => setLabelBarcode('')} aria-label="Remove"><X size={14} /></button>
            </div>
          )}

          <button className="btn btn-primary btn-lg" disabled={!photos.length || step > 0} onClick={checkPhotos}>
            <Sparkles size={18} /> {t('checkThisProduct')}
          </button>

          {step > 0 && (
            <ol className="steps">
              {[1, 2, 3, 4].map((n) => (
                <li key={n} className={n < step ? 'done' : n === step ? 'now' : ''}>{t(`reading${n}`)}</li>
              ))}
            </ol>
          )}
        </section>
      )}
    </div>
  )
}
