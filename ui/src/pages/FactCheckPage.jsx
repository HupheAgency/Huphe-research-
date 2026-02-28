import React, { useState } from 'react'
import { factcheck } from '../api/client'
import { PageWrapper, Card, Alert, Button, Badge, Spinner } from '../components/Card'

const inputStyle = {
  width: '100%', padding: '10px 14px', border: '1px solid #dee2e6',
  borderRadius: 6, fontSize: 14, marginBottom: 12, outline: 'none', fontFamily: 'inherit',
}

export default function FactCheckPage() {
  const [claimsText, setClaimsText] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    const claims = claimsText.split('\n').map(s => s.trim()).filter(Boolean)
    if (claims.length === 0) return
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const { data } = await factcheck({ claims })
      setResult(data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Fact-check mislukt')
    } finally {
      setLoading(false)
    }
  }

  const statusColors = {
    supported: '#28a745', partially_supported: '#fd7e14',
    disputed: '#dc3545', not_found: '#6c757d',
  }

  return (
    <PageWrapper>
      <h1 style={{ marginBottom: 24, color: '#2c2c54' }}>Fact-check (External Research)</h1>
      <Alert type="info">
        Claims worden geanonimiseerd en gesaneerd voordat ze extern worden gecontroleerd.
        Interne/gevoelige informatie wordt automatisch verwijderd.
      </Alert>
      <Card title="Voer claims in (één per regel)">
        {error && <Alert type="error">{error}</Alert>}
        <form onSubmit={handleSubmit}>
          <textarea
            style={{ ...inputStyle, height: 150 }}
            placeholder={`Gen Z gebruikt Instagram voornamelijk voor inspiratie, niet voor directe aankopen.\nHet marktaandeel van brand X in categorie Y is 23%.\nMilieu is een top-3 motivator voor aankoopbeslissingen bij Millennials.`}
            value={claimsText}
            onChange={e => setClaimsText(e.target.value)}
            required
          />
          <Button type="submit" disabled={loading}>
            {loading ? 'Fact-checking...' : 'Controleer claims'}
          </Button>
        </form>
        {loading && (
          <div>
            <Spinner />
            <p style={{ textAlign: 'center', color: '#888', fontSize: 13 }}>
              Bezig met extern onderzoek... (kan 1-2 minuten duren)
            </p>
          </div>
        )}
      </Card>

      {result && (
        <div style={{ marginTop: 24 }}>
          <h2 style={{ marginBottom: 16, color: '#2c2c54' }}>Resultaten</h2>
          {result.verdicts.map((v, i) => (
            <Card key={i} style={{ marginBottom: 16, borderLeft: `4px solid ${statusColors[v.status] || '#ccc'}` }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 }}>
                <p style={{ fontWeight: 600, color: '#2c2c54', flex: 1, paddingRight: 16 }}>{v.claim}</p>
                <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexShrink: 0 }}>
                  <Badge status={v.status} />
                  <span style={{
                    fontSize: 12, fontWeight: 700,
                    color: statusColors[v.status] || '#666',
                  }}>
                    {v.confidence}% confidentie
                  </span>
                </div>
              </div>
              <p style={{ fontSize: 14, color: '#555', marginBottom: 12 }}>{v.rationale}</p>
              {v.evidence.length > 0 && (
                <div>
                  <p style={{ fontSize: 12, fontWeight: 600, color: '#888', marginBottom: 8 }}>Bronnen:</p>
                  {v.evidence.map((e, j) => (
                    <div key={j} style={{ fontSize: 12, color: '#666', marginBottom: 6, padding: '6px 10px', background: '#f8f9ff', borderRadius: 4 }}>
                      <a href={e.url} target="_blank" rel="noopener noreferrer"
                        style={{ color: '#5b5bce', fontWeight: 600 }}>
                        {e.title || e.domain || e.url}
                      </a>
                      <span style={{ color: '#aaa', marginLeft: 8 }}>{e.domain}</span>
                      <span style={{ color: '#aaa', marginLeft: 8 }}>{e.retrieved_at?.substring(0, 10)}</span>
                      <p style={{ marginTop: 4, color: '#666' }}>{e.snippet?.substring(0, 200)}...</p>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </PageWrapper>
  )
}
