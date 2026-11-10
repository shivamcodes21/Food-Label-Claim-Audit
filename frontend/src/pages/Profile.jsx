// Dietary profile: used to personalise every scan (allergy alerts, diet clashes, health goals).
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { BookOpen, Check, LogOut, Plus, X } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../AppContext'
import { LANGUAGES } from '../i18n'

const DIETS = ['any', 'vegetarian', 'eggetarian', 'vegan']
const COMMON_ALLERGIES = ['Milk', 'Gluten', 'Peanut', 'Tree nuts', 'Soy', 'Egg', 'Fish', 'Shellfish', 'Sesame']
const GOALS = ['diabetes', 'high_bp', 'heart', 'weight']

function TagInput({ values, onChange, placeholder, addLabel }) {
  const [text, setText] = useState('')
  const add = () => {
    const v = text.trim()
    if (v && !values.some((x) => x.toLowerCase() === v.toLowerCase())) onChange([...values, v])
    setText('')
  }
  return (
    <div className="stack-sm">
      <div className="chips">
        {values.map((v) => (
          <span key={v} className="chip chip-static">{v}<button className="link" onClick={() => onChange(values.filter((x) => x !== v))} aria-label="Remove"><X size={14} /></button></span>
        ))}
      </div>
      <div className="row">
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder={placeholder}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); add() } }} />
        <button className="btn btn-ghost" type="button" onClick={add} disabled={!text.trim()}><Plus size={18} /> {addLabel}</button>
      </div>
    </div>
  )
}

export default function Profile() {
  const { user, setUser, signOut, t, lang, setLang } = useApp()
  const [form, setForm] = useState({
    name: user.name, dietType: user.dietType, allergies: user.allergies, avoidIngredients: user.avoidIngredients, conditions: user.conditions,
  })
  const [status, setStatus] = useState('')   // '' | 'saving' | 'saved' | error text

  const set = (key, value) => { setForm((f) => ({ ...f, [key]: value })); setStatus('') }
  const toggle = (key, value) => set(key, form[key].includes(value) ? form[key].filter((v) => v !== value) : [...form[key], value])
  const customAllergies = form.allergies.filter((a) => !COMMON_ALLERGIES.includes(a))

  const save = async () => {
    setStatus('saving')
    try {
      setUser(await api.updateProfile(form))
      setStatus('saved')
    } catch (err) {
      setStatus(err.message)
    }
  }

  return (
    <div className="narrow">
      <h1>{t('profile')}</h1>
      <p className="muted">{t('profileSub')}</p>

      <section className="card stack">
        <label>{t('name')}<input value={form.name} onChange={(e) => set('name', e.target.value)} /></label>
        <p className="muted small">{user.email}</p>

        <div>
          <h3>{t('language')}</h3>
          <div className="segmented">
            {LANGUAGES.map((l) => <button key={l.code} className={lang === l.code ? 'active' : ''} onClick={() => setLang(l.code)}>{l.label}</button>)}
          </div>
        </div>

        <div>
          <h3>{t('diet')}</h3>
          <div className="chips">
            {DIETS.map((d) => (
              <button key={d} className={`chip ${form.dietType === d ? 'chip-on' : ''}`} onClick={() => set('dietType', d)}>
                {form.dietType === d && <Check size={14} />} {t(`diet_${d}`)}
              </button>
            ))}
          </div>
        </div>

        <div>
          <h3>{t('myAllergies')}</h3>
          <div className="chips">
            {COMMON_ALLERGIES.map((a) => (
              <button key={a} className={`chip ${form.allergies.includes(a) ? 'chip-on' : ''}`} onClick={() => toggle('allergies', a)}>
                {form.allergies.includes(a) && <Check size={14} />} {a}
              </button>
            ))}
          </div>
          <TagInput values={customAllergies} placeholder={t('addOther')} addLabel={t('add')}
            onChange={(custom) => set('allergies', [...form.allergies.filter((a) => COMMON_ALLERGIES.includes(a)), ...custom])} />
        </div>

        <div>
          <h3>{t('avoidList')}</h3>
          <TagInput values={form.avoidIngredients} onChange={(v) => set('avoidIngredients', v)} placeholder={t('avoidHint')} addLabel={t('add')} />
        </div>

        <div>
          <h3>{t('goals')}</h3>
          <div className="chips">
            {GOALS.map((g) => (
              <button key={g} className={`chip ${form.conditions.includes(g) ? 'chip-on' : ''}`} onClick={() => toggle('conditions', g)}>
                {form.conditions.includes(g) && <Check size={14} />} {t(`goal_${g}`)}
              </button>
            ))}
          </div>
        </div>

        <div className="row">
          <button className="btn btn-primary btn-lg grow" onClick={save} disabled={status === 'saving'}>
            {status === 'saved' ? <><Check size={18} /> {t('saved')}</> : t('save')}
          </button>
        </div>
        {status && !['saving', 'saved'].includes(status) && <div className="alert alert-error">{status}</div>}
      </section>

      <div className="row between profile-foot">
        <Link to="/rules" className="link"><BookOpen size={16} /> {t('rulesLink')}</Link>
        <button className="btn btn-ghost" onClick={signOut}><LogOut size={18} /> {t('logout')}</button>
      </div>
    </div>
  )
}
