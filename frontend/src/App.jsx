import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppProvider, useApp } from './AppContext'
import Layout from './components/Layout'
import Login from './pages/Login'
import Scan from './pages/Scan'
import Result from './pages/Result'
import History from './pages/History'
import Compare from './pages/Compare'
import Profile from './pages/Profile'
import Rules from './pages/Rules'
import Spinner from './components/Spinner'

function Protected({ children }) {
  const { user, loading } = useApp()
  if (loading) return <Spinner full />
  return user ? <Layout>{children}</Layout> : <Navigate to="/login" replace />
}

function AppRoutes() {
  const { user, loading } = useApp()
  return (
    <Routes>
      <Route path="/login" element={loading ? <Spinner full /> : user ? <Navigate to="/" replace /> : <Login />} />
      <Route path="/" element={<Protected><Scan /></Protected>} />
      <Route path="/result/:id" element={<Protected><Result /></Protected>} />
      <Route path="/history" element={<Protected><History /></Protected>} />
      <Route path="/compare" element={<Protected><Compare /></Protected>} />
      <Route path="/profile" element={<Protected><Profile /></Protected>} />
      <Route path="/rules" element={<Protected><Rules /></Protected>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AppProvider>
  )
}
