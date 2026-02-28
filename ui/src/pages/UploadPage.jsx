import React, { useState, useRef } from 'react'
import { uploadDocument, getIngestJob } from '../api/client'
import { PageWrapper, Card, Alert, Button, Badge, Spinner } from '../components/Card'

const inputStyle = {
  width: '100%', padding: '9px 14px', border: '1px solid #dee2e6',
  borderRadius: 6, fontSize: 14, marginBottom: 12, outline: 'none',
}

export default function UploadPage() {
  const [file, setFile] = useState(null)
  const [meta, setMeta] = useState({ title: '', author: '', client: '', category: '', source_date: '' })
  const [status, setStatus] = useState(null)   // {type, message}
  const [job, setJob] = useState(null)
  const [uploading, setUploading] = useState(false)
  const fileRef = useRef()
  const pollRef = useRef()

  const categories = ['research', 'campaign', 'guideline', 'learning', 'other']

  const handleUpload = async (e) => {
    e.preventDefault()
    if (!file) return
    setUploading(true)
    setStatus(null)
    setJob(null)
    try {
      const { data } = await uploadDocument(file, meta)
      setJob(data)
      setStatus({ type: 'success', message: `Upload gestart. Job ID: ${data.id}` })
      // Poll job status
      pollRef.current = setInterval(async () => {
        try {
          const { data: j } = await getIngestJob(data.id)
          setJob(j)
          if (j.status === 'done' || j.status === 'failed') {
            clearInterval(pollRef.current)
            setStatus({
              type: j.status === 'done' ? 'success' : 'error',
              message: j.status === 'done'
                ? 'Document succesvol verwerkt en toegevoegd aan de kennisbank.'
                : `Fout: ${j.error_message}`,
            })
          }
        } catch { clearInterval(pollRef.current) }
      }, 2000)
    } catch (err) {
      setStatus({ type: 'error', message: err.response?.data?.detail || 'Upload mislukt' })
    } finally {
      setUploading(false)
    }
  }

  return (
    <PageWrapper>
      <h1 style={{ marginBottom: 24, color: '#2c2c54' }}>Document uploaden</h1>
      <Card title="Nieuw document toevoegen aan kennisbank">
        {status && <Alert type={status.type === 'success' ? 'success' : 'error'}>{status.message}</Alert>}
        {job && (
          <div style={{ marginBottom: 16, padding: '12px 16px', background: '#f8f9ff', borderRadius: 6 }}>
            <strong>Status:</strong> <Badge status={job.status} /> &nbsp;
            <strong>Voortgang:</strong> {job.progress}%
            <div style={{ height: 6, background: '#e9ecef', borderRadius: 3, marginTop: 8 }}>
              <div style={{ height: '100%', width: `${job.progress}%`, background: '#5b5bce', borderRadius: 3 }} />
            </div>
          </div>
        )}
        <form onSubmit={handleUpload}>
          <div style={{ marginBottom: 16 }}>
            <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>
              Bestand (PDF, DOCX, PPTX, TXT, MD, CSV)
            </label>
            <input ref={fileRef} type="file"
              accept=".pdf,.docx,.pptx,.txt,.md,.csv"
              onChange={e => {
                setFile(e.target.files[0])
                if (!meta.title && e.target.files[0])
                  setMeta(m => ({ ...m, title: e.target.files[0].name.replace(/\.[^.]+$/, '') }))
              }}
              required style={{ fontSize: 13 }} />
          </div>
          <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Titel *</label>
          <input style={inputStyle} value={meta.title}
            onChange={e => setMeta(m => ({ ...m, title: e.target.value }))} required />
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <div>
              <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Auteur</label>
              <input style={inputStyle} value={meta.author}
                onChange={e => setMeta(m => ({ ...m, author: e.target.value }))} />
            </div>
            <div>
              <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Datum</label>
              <input style={inputStyle} type="date" value={meta.source_date}
                onChange={e => setMeta(m => ({ ...m, source_date: e.target.value }))} />
            </div>
            <div>
              <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Klant/Brand</label>
              <input style={inputStyle} value={meta.client}
                onChange={e => setMeta(m => ({ ...m, client: e.target.value }))} />
            </div>
            <div>
              <label style={{ display: 'block', fontWeight: 600, fontSize: 13, marginBottom: 6 }}>Categorie</label>
              <select style={inputStyle} value={meta.category}
                onChange={e => setMeta(m => ({ ...m, category: e.target.value }))}>
                <option value="">-- kies --</option>
                {categories.map(c => <option key={c}>{c}</option>)}
              </select>
            </div>
          </div>
          <Button type="submit" disabled={uploading || !file}>
            {uploading ? 'Uploaden...' : 'Upload & verwerk'}
          </Button>
        </form>
      </Card>
    </PageWrapper>
  )
}
