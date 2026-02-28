import React, { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { generateLocal } from '../api/client'
import { PageWrapper, Card, Alert, Button, Spinner, Badge } from '../components/Card'
import { useNavigate } from 'react-router-dom'

const inputStyle = {
  width: '100%', padding: '10px 14px', border: '1px solid #dee2e6',
  borderRadius: 6, fontSize: 14, marginBottom: 12, outline: 'none',
}

const TEMPLATES = [
  { value: 'campagne_briefing', label: 'Campagne Briefing' },
  { value: 'concept_richtingen', label: 'Concept Richtingen' },
  { value: 'klant_presentatie', label: 'Klant Presentatie' },
  { value: 'custom', label: 'Vrij formaat' },
]

export default function GeneratePage() {
  const [form, setForm] = useState({
    query: '', template: 'campagne_briefing', client: '',
    target_audience: '', channels: '', constraints: '', top_k_sources: 15,
  })
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }))

  const handleGenerate = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const body = {
        query: form.query,
        template: form.template,
        client: form.client || undefined,
        target_audience: form.target_audience || undefined,
        channels: form.channels ? form.channels.split(',').map(s => s.trim()) : undefined,
        constraints: form.constraints || undefined,
        top_k_sources: form.top_k_sources,
      }
      const { data } = await generateLocal(body)
      setResult(data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Genereren mislukt')
    } finally {
      setLoading(false)
    }
  }

  return (
    <PageWrapper>
      <h1 style={{ marginBottom: 24, color: '#2c2c54' }}>Document genereren (Local Mode)</h1>
      <div style={{ display: 'grid', gridTemplateColumns: result ? '380px 1fr' : '1fr', gap: 24 }}>
        <Card title="Configureer document">
          {error && <Alert type="error">{error}</Alert>}
          <form onSubmit={handleGenerate}>
            <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Template</label>
            <select style={inputStyle} value={form.template} onChange={e => set('template', e.target.value)}>
              {TEMPLATES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
            <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Vraag / opdracht *</label>
            <textarea
              style={{ ...inputStyle, height: 120, resize: 'vertical', fontFamily: 'inherit' }}
              placeholder="Maak een campagnebriefing voor product X gericht op doelgroep Y..."
              value={form.query} onChange={e => set('query', e.target.value)} required
            />
            <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Klant/Brand</label>
            <input style={inputStyle} placeholder="bijv. Heineken, Nike..." value={form.client}
              onChange={e => set('client', e.target.value)} />
            <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Doelgroep</label>
            <input style={inputStyle} placeholder="bijv. Millennials 25-35, stedelijk..." value={form.target_audience}
              onChange={e => set('target_audience', e.target.value)} />
            <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Kanalen (komma-gescheiden)</label>
            <input style={inputStyle} placeholder="bijv. Instagram, TikTok, OOH" value={form.channels}
              onChange={e => set('channels', e.target.value)} />
            <Button type="submit" disabled={loading} style={{ width: '100%' }}>
              {loading ? 'Genereren...' : 'Genereer document'}
            </Button>
          </form>
          {loading && <Spinner />}
        </Card>

        {result && (
          <div>
            <Card title={`Gegenereerd: ${result.document.title}`} style={{ marginBottom: 16 }}>
              <div style={{ display: 'flex', gap: 12, marginBottom: 16, flexWrap: 'wrap' }}>
                <Badge status="done" /> &nbsp;
                <span style={{ fontSize: 13, color: '#666' }}>
                  {result.document.citations.length} citaten •
                  Mode: {result.document.mode} •
                  {' '}{result.document.created_at?.substring(0, 10)}
                </span>
                <Button variant="outline" onClick={() => navigate(`/documents/${result.document.id}`)}>
                  Volledig bekijken
                </Button>
              </div>

              {result.warnings.length > 0 && (
                <Alert type="warning">
                  <strong>Waarschuwingen:</strong>
                  <ul style={{ paddingLeft: 16, marginTop: 4 }}>
                    {result.warnings.map((w, i) => <li key={i} style={{ fontSize: 13 }}>{w}</li>)}
                  </ul>
                </Alert>
              )}
              {result.gaps.length > 0 && (
                <Alert type="info">
                  <strong>Lacunes in kennisbank:</strong>
                  <ul style={{ paddingLeft: 16, marginTop: 4 }}>
                    {result.gaps.map((g, i) => <li key={i} style={{ fontSize: 13 }}>{g}</li>)}
                  </ul>
                </Alert>
              )}
            </Card>

            <Card title="Gegenereerd document">
              <div style={{ fontSize: 14, lineHeight: 1.8 }}>
                <ReactMarkdown>{result.document.content_md}</ReactMarkdown>
              </div>
            </Card>

            {result.document.citations.length > 0 && (
              <Card title="Bronverwijzingen" style={{ marginTop: 16 }}>
                <table style={{ width: '100%', fontSize: 13, borderCollapse: 'collapse' }}>
                  <thead>
                    <tr style={{ borderBottom: '2px solid #e9ecef' }}>
                      <th style={{ textAlign: 'left', padding: '6px 12px', color: '#666' }}>Bron</th>
                      <th style={{ textAlign: 'left', padding: '6px 12px', color: '#666' }}>Pagina</th>
                      <th style={{ textAlign: 'left', padding: '6px 12px', color: '#666' }}>Score</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.document.citations.map((c, i) => (
                      <tr key={i} style={{ borderBottom: '1px solid #f0f0f0' }}>
                        <td style={{ padding: '6px 12px' }}>{c.source_title || c.web_url || 'Onbekend'}</td>
                        <td style={{ padding: '6px 12px' }}>{c.page_number || '-'}</td>
                        <td style={{ padding: '6px 12px' }}>{c.relevance_score ? `${(c.relevance_score*100).toFixed(0)}%` : '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            )}
          </div>
        )}
      </div>
    </PageWrapper>
  )
}
