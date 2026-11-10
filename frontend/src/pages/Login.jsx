import { useState } from 'react'
import { ScanBarcode } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../AppContext'
import { LanguageSwitch } from '../components/Layout'

export default function Login() {
  const { signIn, t, lang } = useApp()
  const [mode, setMode] = useState('login')            // 'login' | 'register'
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const update = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  const run = async (action) => {
    setError('')
    setBusy(true)
    try {
      signIn(await action())
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const submit = (e) => {
    e.preventDefault()
    run(() => (mode === 'login'
      ? api.login(form.email, form.password)
      : api.register({ ...form, language: lang })))
  }

  return (
    <div className="auth-page">
      <div className="auth-lang"><LanguageSwitch /></div>
      <div className="auth-card card">
        <div className="auth-logo"><ScanBarcode size={30} /></div>
        <h1>{t('appName')}</h1>
        <p className="muted">{t('tagline')}</p>

        <form onSubmit={submit} className="stack">
          {mode === 'register' && (
            <label>{t('name')}<input name="name" value={form.name} onChange={update} required autoComplete="name" /></label>
          )}
          <label>{t('email')}<input name="email" type="email" value={form.email} onChange={update} required autoComplete="email" /></label>
          <label>
            {t('password')}
            <input name="password" type="password" value={form.password} onChange={update} required minLength={mode === 'register' ? 6 : 1}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'} placeholder={mode === 'register' ? t('passwordHint') : ''} />
          </label>
          {error && <div className="alert alert-error">{error}</div>}
          <button className="btn btn-primary btn-lg" disabled={busy}>{mode === 'login' ? t('login') : t('register')}</button>
        </form>

        <button className="btn btn-ghost btn-lg" disabled={busy} onClick={() => run(api.demo)}>{t('tryDemo')}</button>

        <p className="auth-switch">
          {mode === 'login' ? t('noAccount') : t('haveAccount')}{' '}
          <button className="link" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError('') }}>
            {mode === 'login' ? t('register') : t('login')}
          </button>
        </p>
      </div>
    </div>
  )
}
