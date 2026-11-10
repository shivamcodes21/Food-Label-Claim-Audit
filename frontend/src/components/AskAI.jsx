// "Ask AI" panel: a short chat about the scanned product. Opens as a bottom sheet on phones, a side panel on laptops.
import { useEffect, useRef, useState } from 'react'
import { Send, Sparkles, X } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../AppContext'

// AI answers sometimes contain markdown; show it as plain text with simple bullets
const tidy = (s) => s.replace(/\*\*(.*?)\*\*/g, '$1').replace(/^\s*[*-]\s+/gm, '• ').replace(/^#+\s*/gm, '')

export default function AskAI({ report, onClose }) {
  const { t } = useApp()
  const [messages, setMessages] = useState([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const endRef = useRef(null)

  useEffect(() => { api.chatHistory(report.id).then(setMessages).catch(() => {}) }, [report.id])
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const send = async (question) => {
    question = question.trim()
    if (!question || busy) return
    setText('')
    setMessages((m) => [...m, { role: 'user', content: question }])
    setBusy(true)
    try {
      const { reply } = await api.ask(question, report.id)
      setMessages((m) => [...m, { role: 'assistant', content: reply }])
    } catch (err) {
      setMessages((m) => [...m, { role: 'assistant', content: err.message, error: true }])
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" onClick={(e) => e.stopPropagation()} role="dialog" aria-label={t('askAI')}>
        <div className="sheet-head">
          <div>
            <h2><Sparkles size={18} /> {t('askAI')}</h2>
            <p className="muted small">{report.product.name}</p>
          </div>
          <button className="icon-btn" onClick={onClose} aria-label="Close"><X size={20} /></button>
        </div>

        <div className="chat">
          {messages.length === 0 && (
            <div className="chips suggestions">
              {['q1', 'q2', 'q3', 'q4'].map((q) => <button key={q} className="chip" onClick={() => send(t(q))}>{t(q)}</button>)}
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`bubble bubble-${m.role} ${m.error ? 'bubble-error' : ''}`}>{tidy(m.content)}</div>
          ))}
          {busy && <div className="bubble bubble-assistant typing">{t('thinking')}</div>}
          <div ref={endRef} />
        </div>

        <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(text) }}>
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder={t('askPlaceholder')} maxLength={500} autoFocus />
          <button className="btn btn-primary" disabled={busy || !text.trim()} aria-label={t('send')}><Send size={18} /></button>
        </form>
        <p className="muted small center">{t('aiNote')}</p>
      </div>
    </div>
  )
}
