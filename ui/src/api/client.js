import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

// Attach JWT token to all requests
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Auto-logout on 401
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('token')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

// Auth
export const login = (email, password) => {
  const form = new FormData()
  form.append('username', email)
  form.append('password', password)
  return api.post('/auth/token', form)
}
export const getMe = () => api.get('/auth/me')

// Ingest
export const uploadDocument = (file, meta) => {
  const form = new FormData()
  form.append('file', file)
  Object.entries(meta).forEach(([k, v]) => v && form.append(k, v))
  return api.post('/ingest/', form)
}
export const getSources = (params) => api.get('/ingest/sources', { params })
export const getIngestJob = (id) => api.get(`/ingest/jobs/${id}`)
export const deleteSource = (id) => api.delete(`/ingest/sources/${id}`)

// Search
export const searchLocal = (body) => api.post('/search/local', body)

// Generate
export const generateLocal = (body) => api.post('/generate/local', body)
export const getDocument = (id) => api.get(`/generate/documents/${id}`)
export const listDocuments = (params) => api.get('/documents/', { params })

// Research / Fact-check
export const startResearch = (body) => api.post('/research/external', body)
export const getResearchJob = (id) => api.get(`/research/jobs/${id}`)
export const factcheck = (body) => api.post('/factcheck/', body)

export default api
