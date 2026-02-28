import React, { useState, useEffect } from 'react'
import { Routes, Route, Link, useNavigate, Navigate } from 'react-router-dom'
import { getMe } from './api/client'
import LoginPage from './pages/LoginPage'
import UploadPage from './pages/UploadPage'
import SearchPage from './pages/SearchPage'
import GeneratePage from './pages/GeneratePage'
import FactCheckPage from './pages/FactCheckPage'
import DocumentsPage from './pages/DocumentsPage'
import DocumentDetailPage from './pages/DocumentDetailPage'

const styles = {
  nav: {
    background: '#1a1a2e', color: '#fff', padding: '0 24px',
    display: 'flex', alignItems: 'center', gap: 24, height: 56,
  },
  navBrand: { fontWeight: 700, fontSize: 16, color: '#e0e0ff', textDecoration: 'none' },
  navLink: { color: '#b0b0d0', textDecoration: 'none', fontSize: 14, padding: '4px 8px', borderRadius: 4 },
  navRight: { marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 16 },
  badge: {
    background: '#2d2d5e', color: '#9999ff', fontSize: 11,
    padding: '2px 8px', borderRadius: 12, fontWeight: 600,
  },
  logoutBtn: {
    background: 'transparent', border: '1px solid #444', color: '#aaa',
    padding: '4px 12px', borderRadius: 4, cursor: 'pointer', fontSize: 13,
  },
}

function PrivateRoute({ user, children }) {
  if (!localStorage.getItem('token')) return <Navigate to="/login" replace />
  return children
}

export default function App() {
  const [user, setUser] = useState(null)
  const navigate = useNavigate()

  useEffect(() => {
    if (localStorage.getItem('token')) {
      getMe().then(r => setUser(r.data)).catch(() => {
        localStorage.removeItem('token')
        navigate('/login')
      })
    }
  }, [])

  const handleLogout = () => {
    localStorage.removeItem('token')
    setUser(null)
    navigate('/login')
  }

  const isLoggedIn = !!localStorage.getItem('token')

  return (
    <>
      {isLoggedIn && (
        <nav style={styles.nav}>
          <Link to="/" style={styles.navBrand}>Research & Docs</Link>
          <Link to="/upload" style={styles.navLink}>Upload</Link>
          <Link to="/search" style={styles.navLink}>Zoeken</Link>
          <Link to="/generate" style={styles.navLink}>Genereer</Link>
          <Link to="/factcheck" style={styles.navLink}>Fact-check</Link>
          <Link to="/documents" style={styles.navLink}>Documenten</Link>
          <div style={styles.navRight}>
            {user && (
              <>
                <span style={styles.badge}>{user.role}</span>
                <span style={{ color: '#888', fontSize: 13 }}>{user.email}</span>
              </>
            )}
            <button style={styles.logoutBtn} onClick={handleLogout}>Uitloggen</button>
          </div>
        </nav>
      )}

      <Routes>
        <Route path="/login" element={<LoginPage onLogin={setUser} />} />
        <Route path="/upload" element={<PrivateRoute user={user}><UploadPage /></PrivateRoute>} />
        <Route path="/search" element={<PrivateRoute user={user}><SearchPage /></PrivateRoute>} />
        <Route path="/generate" element={<PrivateRoute user={user}><GeneratePage /></PrivateRoute>} />
        <Route path="/factcheck" element={<PrivateRoute user={user}><FactCheckPage /></PrivateRoute>} />
        <Route path="/documents" element={<PrivateRoute user={user}><DocumentsPage /></PrivateRoute>} />
        <Route path="/documents/:id" element={<PrivateRoute user={user}><DocumentDetailPage /></PrivateRoute>} />
        <Route path="/" element={isLoggedIn ? <Navigate to="/generate" /> : <Navigate to="/login" />} />
      </Routes>
    </>
  )
}
