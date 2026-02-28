import React, { useState } from 'react'
import { searchLocal } from '../api/client'
import { PageWrapper, Card, Alert, Button, Spinner } from '../components/Card'

const inputStyle = {
  width: '100%', padding: '10px 14px', border: '1px solid #dee2e6',
  borderRadius: 6, fontSize: 14, marginBottom: 12, outline: 'none',
}

export default function SearchPage() {
  const [query, setQuery] = useState('')
  const [client, setClient] = useState('')
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSearch = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    setResults(null)
    try {
      const { data } = await searchLocal({ query, top_k: 10, client: client || undefined, min_score: 0.3 })
      setResults(data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Zoeken mislukt')
    } finally {
      setLoading(false)
    }
  }

  return (
    <PageWrapper>
      <h1 style={{ marginBottom: 24, color: '#2c2c54' }}>Lokale kennisbank doorzoeken</h1>
      <Card title="Zoeken in lokale bronnen">
        <form onSubmit={handleSearch}>
          <textarea
            style={{ ...inputStyle, height: 80, resize: 'vertical', fontFamily: 'inherit' }}
            placeholder="Stel een vraag of voer trefwoorden in..."
            value={query}
            onChange={e => setQuery(e.target.value)}
            required
          />
          <div style={{ display: 'flex', gap: 12, marginBottom: 16 }}>
            <input style={{ ...inputStyle, marginBottom: 0, flex: 1 }} placeholder="Filter op klant (optioneel)"
              value={client} onChange={e => setClient(e.target.value)} />
            <Button type="submit" disabled={loading}>{loading ? 'Zoeken...' : 'Zoeken'}</Button>
          </div>
        </form>
        {error && <Alert type="error">{error}</Alert>}
      </Card>

      {loading && <Spinner />}

      {results && (
        <div style={{ marginTop: 24 }}>
          <p style={{ color: '#666', marginBottom: 16, fontSize: 14 }}>
            {results.total_found} resultaten gevonden voor "{results.query}"
          </p>
          {results.results.map((r, i) => (
            <Card key={r.chunk_id} style={{ marginBottom: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 8 }}>
                <div>
                  <span style={{ fontWeight: 600, color: '#2c2c54' }}>{r.source_title}</span>
                  {r.page_number && <span style={{ color: '#888', fontSize: 12, marginLeft: 8 }}>p.{r.page_number}</span>}
                  {r.slide_number && <span style={{ color: '#888', fontSize: 12, marginLeft: 8 }}>slide {r.slide_number}</span>}
                  <span style={{ marginLeft: 8, fontSize: 11, background: '#f0f0ff', color: '#5b5bce', padding: '1px 6px', borderRadius: 10 }}>
                    {r.source_type}
                  </span>
                </div>
                <span style={{ fontSize: 12, color: '#5b5bce', fontWeight: 600 }}>
                  {(r.score * 100).toFixed(0)}% match
                </span>
              </div>
              <p style={{ fontSize: 14, color: '#444', lineHeight: 1.6 }}>{r.text}</p>
              {r.metadata?.client && (
                <div style={{ marginTop: 8, fontSize: 12, color: '#888' }}>
                  Klant: {r.metadata.client} {r.metadata.category && `• ${r.metadata.category}`}
                </div>
              )}
            </Card>
          ))}
          {results.total_found === 0 && (
            <Alert type="warning">Geen resultaten gevonden. Voeg meer bronnen toe via Upload.</Alert>
          )}
        </div>
      )}
    </PageWrapper>
  )
}
