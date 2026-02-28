import React from 'react'

const s = {
  card: {
    background: '#fff', borderRadius: 8, border: '1px solid #e9ecef',
    boxShadow: '0 1px 4px rgba(0,0,0,0.06)', overflow: 'hidden',
  },
  header: {
    padding: '14px 20px', borderBottom: '1px solid #f0f0f0',
    fontWeight: 600, fontSize: 15, color: '#2c2c54',
  },
  body: { padding: 20 },
}

export function Card({ title, children, style }) {
  return (
    <div style={{ ...s.card, ...style }}>
      {title && <div style={s.header}>{title}</div>}
      <div style={s.body}>{children}</div>
    </div>
  )
}

export function PageWrapper({ children }) {
  return (
    <div style={{ maxWidth: 1000, margin: '32px auto', padding: '0 24px' }}>
      {children}
    </div>
  )
}

export function Badge({ status }) {
  const colors = {
    supported: '#28a745', partially_supported: '#fd7e14',
    disputed: '#dc3545', not_found: '#6c757d',
    done: '#28a745', processing: '#007bff',
    failed: '#dc3545', pending: '#6c757d',
  }
  return (
    <span style={{
      background: (colors[status] || '#6c757d') + '22',
      color: colors[status] || '#6c757d',
      border: `1px solid ${colors[status] || '#6c757d'}44`,
      padding: '2px 10px', borderRadius: 12, fontSize: 12, fontWeight: 600,
    }}>
      {status}
    </span>
  )
}

export function Spinner() {
  return (
    <div style={{ textAlign: 'center', padding: 40, color: '#888' }}>
      <div style={{
        width: 32, height: 32, border: '3px solid #e0e0e0',
        borderTopColor: '#5b5bce', borderRadius: '50%',
        animation: 'spin 0.8s linear infinite', margin: '0 auto 12px',
      }} />
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      Laden...
    </div>
  )
}

export function Alert({ type = 'info', children }) {
  const colors = {
    info: '#cce5ff', success: '#d4edda', warning: '#fff3cd', error: '#f8d7da',
  }
  const textColors = {
    info: '#004085', success: '#155724', warning: '#856404', error: '#721c24',
  }
  return (
    <div style={{
      background: colors[type], color: textColors[type],
      padding: '10px 16px', borderRadius: 6, fontSize: 14, marginBottom: 16,
    }}>
      {children}
    </div>
  )
}

export function Button({ children, onClick, variant = 'primary', disabled, style, type = 'button' }) {
  const base = {
    padding: '9px 20px', borderRadius: 6, border: 'none', cursor: disabled ? 'not-allowed' : 'pointer',
    fontWeight: 600, fontSize: 14, opacity: disabled ? 0.6 : 1, transition: 'opacity 0.2s',
  }
  const variants = {
    primary: { background: '#5b5bce', color: '#fff' },
    secondary: { background: '#e9ecef', color: '#495057' },
    danger: { background: '#dc3545', color: '#fff' },
    outline: { background: 'transparent', border: '1px solid #5b5bce', color: '#5b5bce' },
  }
  return (
    <button type={type} onClick={onClick} disabled={disabled} style={{ ...base, ...variants[variant], ...style }}>
      {children}
    </button>
  )
}
