import { useState, useEffect } from 'react'
import { IconPlus } from './Icons'

const SCRAPING_STEPS = [
  'Resolving Google Maps shortlink & launching browser',
  'Extracting business metadata (address, phone, category)',
  'Downloading recent customer reviews & opinions',
  'Owl Alpha: Analyzing digital footprint & rating conversion rates'
]

export default function AddBusinessModal({ onClose, onCreated }) {
  const [name, setName] = useState('')
  const [website, setWebsite] = useState('')
  const [industry, setIndustry] = useState('Real Estate')
  const [mapsUrl, setMapsUrl] = useState('')
  const [loading, setLoading] = useState(false)
  const [currentStep, setCurrentStep] = useState(0)

  useEffect(() => {
    let interval
    if (loading && mapsUrl) {
      setCurrentStep(0)
      interval = setInterval(() => {
        setCurrentStep(prev => Math.min(prev + 1, SCRAPING_STEPS.length - 1))
      }, 5000)
    }
    return () => {
      if (interval) clearInterval(interval)
    }
  }, [loading, mapsUrl])

  const handleSubmit = async () => {
    if (mapsUrl) {
      setLoading(true)
      try {
        const res = await fetch('/api/scrape/maps/lookup', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ url: mapsUrl }),
        })
        const data = await res.json()
        if (data.business && data.business.id) {
          onCreated(data.business.id)
        } else {
          alert('Failed to scrape Google Maps: ' + (data.error || 'Unknown error'))
        }
      } catch (e) {
        alert('Network error: ' + e.message)
      } finally {
        setLoading(false)
      }
      return
    }

    if (!name) return
    setLoading(true)
    try {
      const res = await fetch('/api/businesses', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, website, industry }),
      })
      const biz = await res.json()
      onCreated(biz.id)
    } catch (e) {
      alert('Error creating business: ' + e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={e => e.stopPropagation()} style={{ minWidth: '420px' }}>
        {loading && mapsUrl ? (
          <div style={{ padding: '1rem 0', display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            <div style={{ textAlign: 'center' }}>
              <div className="spinner" style={{ width: '2.5rem', height: '2.5rem', borderWidth: '3px', marginBottom: '1rem' }} />
              <h2 style={{ fontSize: '1.25rem', fontWeight: '700', color: 'var(--text-main)' }}>Analyzing Business</h2>
              <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: '0.25rem' }}>
                Owl Alpha is performing GMB & Local SEO scraping...
              </p>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', background: 'var(--bg-subtle)', padding: '1.25rem', borderRadius: 'var(--radius)', border: '1px solid var(--border)' }}>
              {SCRAPING_STEPS.map((step, idx) => {
                const isDone = idx < currentStep
                const isActive = idx === currentStep
                return (
                  <div key={idx} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', opacity: isDone || isActive ? 1 : 0.4 }}>
                    <div style={{
                      width: '20px',
                      height: '20px',
                      borderRadius: '50%',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontSize: '0.75rem',
                      fontWeight: 'bold',
                      background: isDone ? '#2563EB' : isActive ? 'var(--primary)' : 'var(--text-muted)',
                      color: 'white',
                      transition: 'all 0.3s ease'
                    }}>
                      {isDone ? '✓' : idx + 1}
                    </div>
                    <span style={{
                      fontSize: '0.82rem',
                      fontWeight: isActive ? '600' : 'normal',
                      color: isActive ? 'var(--text-main)' : 'var(--text-secondary)'
                    }}>
                      {step}
                    </span>
                  </div>
                )
              })}
            </div>
          </div>
        ) : (
          <>
            <h2>Add New Business</h2>
            <p className="modal-subtitle">Register a business entity manually or scrape details automatically from Google Maps.</p>
            
            <div className="form-group">
              <label>Google Maps URL (Auto-Scrape & Fill)</label>
              <input
                type="text"
                placeholder="e.g. https://maps.app.goo.gl/..."
                value={mapsUrl}
                onChange={e => setMapsUrl(e.target.value)}
                disabled={loading}
              />
              <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '0.25rem', display: 'block' }}>
                If provided, we will automatically scrape reviews, address, website, and details.
              </span>
            </div>

            {!mapsUrl && (
              <>
                <div className="form-group">
                  <label>Business Name</label>
                  <input
                    type="text"
                    placeholder="e.g. Horizon Realty"
                    value={name}
                    onChange={e => setName(e.target.value)}
                    disabled={loading}
                  />
                </div>
                <div className="form-group">
                  <label>Website</label>
                  <input
                    type="text"
                    placeholder="e.g. horizonrealty.com"
                    value={website}
                    onChange={e => setWebsite(e.target.value)}
                    disabled={loading}
                  />
                </div>
                <div className="form-group">
                  <label>Industry</label>
                  <select value={industry} onChange={e => setIndustry(e.target.value)} disabled={loading}>
                    <option value="Real Estate">Real Estate</option>
                    <option value="Hospitality">Hospitality</option>
                    <option value="Travel">Travel</option>
                    <option value="Recruitment">Recruitment</option>
                    <option value="Local Services">Local Services</option>
                  </select>
                </div>
              </>
            )}

            <div className="modal-actions">
              <button className="btn btn-secondary" onClick={onClose} disabled={loading}>Cancel</button>
              <button className="btn btn-primary" onClick={handleSubmit} disabled={loading || (!mapsUrl && !name)}>
                {loading ? <div className="spinner" /> : <><IconPlus /> {mapsUrl ? 'Scrape & Audit' : 'Start Audit'}</>}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
