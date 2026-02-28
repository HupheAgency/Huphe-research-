import React, { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import ReactMarkdown from 'react-markdown'
import { getDocument } from '../api/client'
import { PageWrapper, Card, Badge, Spinner, Alert } from '../components/Card'

export default function DocumentDetailPage() {
  const { id } = useParams()
  const [doc, setDoc] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    getDocument(id)
      .then(r => setDoc(r.data))
      .catch(e => setError(e.response?.data?.detail || 'Document niet gevonden'))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) return <PageWrapper><Spinner /></PageWrapper>
  if (error) return <PageWrapper><Alert type="error">{error}</Alert></PageWrapper>
  if (!doc) return null

  const localCitations = doc.citations.filter(c => c.citation_type === 'local')
  const webCitations = doc.citations.filter(c => c.citation_type === 'web')

  return (
    <PageWrapper>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 24 }}>
        <div>
          <h1 style={{ color: '#2c2c54', marginBottom: 4 }}>{doc.title}</h1>
          <p style={{ color: '#888', fontSize: 13 }}>
            {doc.template} • Mode: <strong>{doc.mode}</strong> •
            {doc.client && ` Klant: ${doc.client} •`}
            {' '}{doc.created_at?.substring(0, 16).replace('T', ' ')}
          </p>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: 24 }}>
        <Card title="Document inhoud">
          <div style={{ fontSize: 14, lineHeight: 1.9, color: '#333' }}>
            <ReactMarkdown>{doc.content_md}</ReactMarkdown>
          </div>
        </Card>

        <div>
          <Card title={`Lokale bronnen (${localCitations.length})`} style={{ marginBottom: 16 }}>
            {localCitations.length === 0 && <p style={{ color: '#888', fontSize: 13 }}>Geen lokale citaten</p>}
            {localCitations.map((c, i) => (
              <div key={i} style={{ padding: '8px 0', borderBottom: '1px solid #f0f0f0', fontSize: 13 }}>
                <p style={{ fontWeight: 600, color: '#2c2c54' }}>{c.source_title || 'Onbekende bron'}</p>
                {c.page_number && <p style={{ color: '#888' }}>p.{c.page_number}</p>}
                {c.relevance_score && (
                  <p style={{ color: '#5b5bce', fontSize: 12 }}>
                    {(c.relevance_score * 100).toFixed(0)}% relevantie
                  </p>
                )}
              </div>
            ))}
          </Card>

          {webCitations.length > 0 && (
            <Card title={`Web bronnen (${webCitations.length})`}>
              {webCitations.map((c, i) => (
                <div key={i} style={{ padding: '8px 0', borderBottom: '1px solid #f0f0f0', fontSize: 13 }}>
                  <a href={c.web_url} target="_blank" rel="noopener noreferrer"
                    style={{ color: '#5b5bce', fontWeight: 600, fontSize: 12 }}>
                    {c.web_title || c.web_url}
                  </a>
                  {c.web_domain && <p style={{ color: '#888', fontSize: 11 }}>{c.web_domain}</p>}
                  {c.web_retrieved_at && (
                    <p style={{ color: '#aaa', fontSize: 11 }}>{c.web_retrieved_at?.substring(0, 10)}</p>
                  )}
                </div>
              ))}
            </Card>
          )}
        </div>
      </div>
    </PageWrapper>
  )
}
