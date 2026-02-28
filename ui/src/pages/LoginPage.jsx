import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { login, getMe } from '../api/client'

const s = {
  wrap: { minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#f0f2ff' },
  box: { background: '#fff', borderRadius: 12, padding: 40, width: 360, boxShadow: '0 4px 24px rgba(0,0,0,0.1)' },
  title: { fontSize: 22, fontWeight: 700, color: '#2c2c54', marginBottom: 8 },
  sub: { color: '#888', fontSize: 13, marginBottom: 28 },
  label: { display: 'block', fontSize: 13, fontWeight: 600, color: '#495057', marginBottom: 6 },
  input: {
    width: '100%', padding: '10px 14px', border: '1px solid #dee2e6', borderRadius: 6,
    fontSize: 14, outline: 'none', marginBottom: 16,
  },
  btn: {
    width: '100%', padding: '11px 0', background: '#5b5bce', color: '#fff',
    border: 'none', borderRadius: 6, fontWeight: 700, fontSize: 15, cursor: 'pointer',
  },
  err: { color: '#dc3545', fontSize: 13, marginBottom: 12 },
  lock: { textAlign: 'center', fontSize: 11, color: '#aaa', marginTop: 20 },
}

export default function LoginPage({ onLogin }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const { data } = await login(email, password)
      localStorage.setItem('token', data.access_token)
      const me = await getMe()
      onLogin(me.data)
      navigate('/generate')
    } catch (err) {
      setError(err.response?.data?.detail || 'Login mislukt. Controleer je gegevens.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={s.wrap}>
      <div style={s.box}>
        <div style={s.title}>Research & Docs</div>
        <div style={s.sub}>Intern platform — alleen geautoriseerde medewerkers</div>
        {error && <div style={s.err}>{error}</div>}
        <form onSubmit={handleSubmit}>
          <label style={s.label}>E-mailadres</label>
          <input style={s.input} type="email" value={email}
            onChange={e => setEmail(e.target.value)} required autoComplete="email" />
          <label style={s.label}>Wachtwoord</label>
          <input style={s.input} type="password" value={password}
            onChange={e => setPassword(e.target.value)} required autoComplete="current-password" />
          <button style={s.btn} type="submit" disabled={loading}>
            {loading ? 'Bezig...' : 'Inloggen'}
          </button>
        </form>
        <div style={s.lock}>Alle sessies worden geauditlogd. Geen derde partijen.</div>
      </div>
    </div>
  )
}
