import React, { useEffect, useState } from 'react'
import { listDocuments } from '../api/client'
import { PageWrapper, Card, Badge, Spinner, Alert } from '../components/Card'
import { Link } from 'react-router-dom'

export default function DocumentsPage() {
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    listDocuments()
      .then(r => setDocs(r.data))
      .catch(e => setError(e.response?.data?.detail || 'Laden mislukt'))
      .finally(() => setLoading(false))
  }, [])

  const modeColors = { local: '#5b5bce', external: '#fd7e14', hybrid: '#28a745' }

  return (
    <PageWrapper>
      <h1 style={{ marginBottom: 24, color: '#2c2c54' }}>Gegenereerde documenten</h1>
      {loading && <Spinner />}
      {error && <Alert type="error">{error}</Alert>}
      {!loading && docs.length === 0 && (
        <Alert type="info">Nog geen documenten gegenereerd. Ga naar <Link to="/generate">Genereer</Link>.</Alert>
      )}
      <div style={{ display: 'grid', gap: 12 }}>
        {docs.map(d => (
          <Link key={d.id} to={`/documents/${d.id}`} style={{ textDecoration: 'none' }}>
            <Card style={{ ':hover': { borderColor: '#5b5bce' } }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <p style={{ fontWeight: 600, color: '#2c2c54', marginBottom: 4 }}>{d.title}</p>
                  <p style={{ fontSize: 13, color: '#888' }}>
                    {d.template} • {d.client || 'Geen klant'} • {d.created_at?.substring(0, 10)}
                  </p>
                </div>
                <span style={{
                  fontSize: 11, fontWeight: 700, color: modeColors[d.mode] || '#666',
                  background: (modeColors[d.mode] || '#666') + '22',
                  padding: '3px 10px', borderRadius: 12,
                }}>
                  {d.mode}
                </span>
              </div>
            </Card>
          </Link>
        ))}
      </div>
    </PageWrapper>
  )
}
