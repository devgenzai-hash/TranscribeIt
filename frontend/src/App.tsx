import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth/AuthContext'
import Layout from './components/Layout'
import APIKeys from './pages/APIKeys'
import Chat from './pages/Chat'
import Dashboard from './pages/Dashboard'
import JobResult from './pages/JobResult'
import LLMSettings from './pages/LLMSettings'
import Login from './pages/Login'
import Register from './pages/Register'
import Search from './pages/Search'
import Transcribe from './pages/Transcribe'

function Private({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="p-8 text-slate-500">Loading…</div>
  if (!user) return <Navigate to="/login" replace />
  return <Layout>{children}</Layout>
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/" element={<Private><Dashboard /></Private>} />
      <Route path="/transcribe" element={<Private><Transcribe /></Private>} />
      <Route path="/jobs/:id" element={<Private><JobResult /></Private>} />
      <Route path="/search" element={<Private><Search /></Private>} />
      <Route path="/chat" element={<Private><Chat /></Private>} />
      <Route path="/settings/llm" element={<Private><LLMSettings /></Private>} />
      <Route path="/keys" element={<Private><APIKeys /></Private>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
