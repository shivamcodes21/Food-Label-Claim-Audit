// Shared app state: the logged-in user and the chosen language.
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'
import { strings } from './i18n'

const AppContext = createContext(null)

export function AppProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(getToken()))
  const [lang, setLangState] = useState(localStorage.getItem('fla_lang') || 'en')

  // On page load: if we have a saved token, fetch the user it belongs to
  useEffect(() => {
    if (!getToken()) return
    api.me()
      .then((u) => { setUser(u); setLangState(u.language) })
      .catch(() => setToken(null))
      .finally(() => setLoading(false))
  }, [])

  const signIn = ({ token, user: u }) => {
    setToken(token)
    setUser(u)
    if (u.language) setLangState(u.language)
  }

  const signOut = () => {
    setToken(null)
    setUser(null)
  }

  const setLang = async (code) => {
    setLangState(code)
    localStorage.setItem('fla_lang', code)
    if (user) setUser(await api.updateProfile({ language: code }))   // so AI answers come in this language too
  }

  const t = useCallback((key) => strings[lang]?.[key] ?? strings.en[key] ?? key, [lang])

  return (
    <AppContext.Provider value={{ user, setUser, loading, signIn, signOut, lang, setLang, t }}>
      {children}
    </AppContext.Provider>
  )
}

export const useApp = () => useContext(AppContext)
