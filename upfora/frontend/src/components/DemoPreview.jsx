import { useState, useEffect, useRef } from 'react'
import { IconEye, IconBack, IconExternal, IconEdit, IconPlus, IconHistory, IconClock, IconDownload, IconSparkle } from './Icons'

const DESIGN_PROMPTS = [
  'Make this demo feel premium and agency-designed with stronger typography, spacing, contrast, and conversion-focused CTAs.',
  'Redesign the hero and above-the-fold section to look more distinctive, less template-like, and more memorable on mobile.',
  'Improve the full visual system: color palette, cards, shadows, section rhythm, hover states, and mobile responsiveness.',
  'Make the design more elegant and high-end while keeping the same business content and improving trust signals.'
]

export default function DemoPreview({ businessId, onBack, initialHtml }) {
  const [demos, setDemos] = useState([])
  const [selectedDemo, setSelectedDemo] = useState(null)
  const [html, setHtml] = useState('')
  const [prompt, setPrompt] = useState('')
  const [loading, setLoading] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [selectedModel, setSelectedModel] = useState('owl')
  const iframeRef = useRef(null)

  useEffect(() => {
    if (initialHtml) {
      setHtml(initialHtml)
    }
    if (businessId) {
      fetch(`/api/businesses/${businessId}/demos`)
        .then(r => r.json())
        .then(list => {
          setDemos(list)
          if (list.length > 0 && !initialHtml) {
            loadDemo(list[0].id)
          }
        })
    }
  }, [businessId, initialHtml])

  const loadDemo = async (id) => {
    setSelectedDemo(id)
    const res = await fetch(`/api/businesses/${businessId}/demos/${id}`)
    const data = await res.json()
    setHtml(data.html || '')
  }

  const generateNew = async () => {
    setGenerating(true)
    try {
      const res = await fetch(`/api/businesses/${businessId}/demo/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model: selectedModel }),
        timeout: 180000
      })
      const data = await res.json()
      if (data.html) {
        setHtml(data.html)
        const listRes = await fetch(`/api/businesses/${businessId}/demos`)
        setDemos(await listRes.json())
        setSelectedDemo(data.id)
      }
    } catch (e) {
      alert('Generation failed: ' + e.message)
    }
    setGenerating(false)
  }

  const modifyDemo = async () => {
    if (!prompt.trim() || !selectedDemo) return
    setLoading(true)
    try {
      const res = await fetch(`/api/businesses/${businessId}/demos/${selectedDemo}/modify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt, model: selectedModel }),
        timeout: 180000
      })
      const data = await res.json()
      if (data.html) {
        setHtml(data.html)
        setPrompt('')
        const listRes = await fetch(`/api/businesses/${businessId}/demos`)
        setDemos(await listRes.json())
        setSelectedDemo(data.id)
      }
    } catch (e) {
      alert('Modification failed: ' + e.message)
    }
    setLoading(false)
  }

  const downloadDemo = async (id = selectedDemo) => {
    if (businessId && id) {
      try {
        const res = await fetch(`/api/businesses/${businessId}/demos/${id}`)
        const data = await res.json()
        if (!res.ok || !data.html) throw new Error(data.error || 'Demo version not found')
        const blob = new Blob([data.html], { type: 'text/html' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `demo-version-${id}.html`
        document.body.appendChild(a)
        a.click()
        a.remove()
        URL.revokeObjectURL(url)
      } catch (e) {
        alert('Download failed: ' + e.message)
      }
      return
    }

    if (html) {
      const blob = new Blob([html], { type: 'text/html' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'demo-preview.html'
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    }
  }

  const useDesignPrompt = (text) => {
    setPrompt(text)
  }

  const formatDate = (d) => {
    if (!d) return ''
    const dt = new Date(d + 'Z')
    return dt.toLocaleDateString() + ' ' + dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  return (
    <section className="fade-in" style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div className="demo-header">
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
          <button className="btn btn-ghost" onClick={onBack}>
            <IconBack /> Back
          </button>
          <h2><IconEye /> Website Preview</h2>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)', fontWeight: 600 }}>Model:</span>
            <select
              value={selectedModel}
              onChange={e => setSelectedModel(e.target.value)}
              disabled={generating || loading}
              style={{
                padding: '0.35rem 0.65rem',
                borderRadius: 'var(--radius-sm)',
                border: '1px solid var(--border)',
                background: 'var(--bg-surface)',
                color: 'var(--text-main)',
                fontSize: '0.8rem',
                fontWeight: 500,
                outline: 'none',
                cursor: 'pointer'
              }}
            >
              <option value="owl">🦉 Owl Alpha</option>
              <option value="north-mini">🧠 North Mini Code (free)</option>
              <option value="laguna-m">🌊 Laguna M.1</option>
              <option value="laguna-xs">🌊 Laguna XS.2 (free)</option>
            </select>
          </div>
          <button className="btn btn-primary" onClick={generateNew} disabled={generating}>
            {generating ? <div className="spinner" /> : <><IconPlus /> New Design</>}
          </button>
        </div>
      </div>

      <div className="demo-layout">
        {/* Sidebar: demo history */}
        <div className="demo-history-sidebar">
          <div className="sidebar-label"><IconHistory /> Previous Designs</div>
          {demos.map(d => (
            <div
              key={d.id}
              className={`demo-history-item ${selectedDemo === d.id ? 'active' : ''}`}
              onClick={() => loadDemo(d.id)}
            >
              <div className="demo-history-top">
                <div className="demo-id">Version #{d.id}</div>
                <button
                  className="demo-download-btn"
                  title="Download this version"
                  onClick={(e) => {
                    e.stopPropagation()
                    downloadDemo(d.id)
                  }}
                >
                  <IconDownload />
                </button>
              </div>
              <div className="demo-date"><IconClock /> {formatDate(d.created_at)}</div>
            </div>
          ))}
          {demos.length === 0 && (
            <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem', padding: '0.75rem 0' }}>
              No demos yet. Click "New Design" to create one.
            </div>
          )}
        </div>

        {/* Main: preview + modify */}
        <div className="demo-main-area">
          <div className="demo-preview-frame">
            {generating ? (
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: '1rem', padding: '2rem', textAlign: 'center', background: 'var(--bg-card)' }}>
                <div className="spinner" style={{ width: '3rem', height: '3rem', borderWidth: '3.5px' }} />
                <h3 style={{ color: 'var(--text-main)', margin: 0, fontSize: '1.1rem', fontWeight: 600 }}>
                  {selectedModel === 'laguna-m' ? '🌊 Laguna M.1' : selectedModel === 'laguna-xs' ? '🌊 Laguna XS.2' : selectedModel === 'north-mini' ? '🧠 North Mini Code' : '🦉 Owl Alpha'} is generating your custom premium website...
                </h3>
                <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', maxWidth: '400px', margin: 0, lineHeight: 1.5 }}>
                  Crafting unique layout styling, copywriting content, and embedding interactive components. This normally takes 30 to 90 seconds.
                </p>
              </div>
            ) : loading ? (
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: '1rem', padding: '2rem', textAlign: 'center', background: 'var(--bg-card)' }}>
                <div className="spinner" style={{ width: '3rem', height: '3rem', borderWidth: '3.5px' }} />
                <h3 style={{ color: 'var(--text-main)', margin: 0, fontSize: '1.1rem', fontWeight: 600 }}>
                  {selectedModel === 'laguna-m' ? '🌊 Laguna M.1' : selectedModel === 'laguna-xs' ? '🌊 Laguna XS.2' : selectedModel === 'north-mini' ? '🧠 North Mini Code' : '🦉 Owl Alpha'} is modifying your website design...
                </h3>
                <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', maxWidth: '400px', margin: 0, lineHeight: 1.5 }}>
                  Refining the UI, layout hierarchy, copywriting, and styling to match your custom request. This may take up to a minute.
                </p>
              </div>
            ) : html ? (
              <iframe ref={iframeRef} srcDoc={html} style={{ width: '100%', height: '100%', border: 'none' }} title="Demo Preview" sandbox="allow-scripts allow-forms" />
            ) : (
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)' }}>
                No demo selected
              </div>
            )}
          </div>

          <div className="demo-modify-bar">
            <input
              type="text"
              value={prompt}
              onChange={e => setPrompt(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') modifyDemo() }}
              placeholder="Tell Owl how to improve this demo UI/design..."
            />
            <button className="btn btn-primary btn-sm" onClick={modifyDemo} disabled={loading || !prompt.trim()}>
              {loading ? <div className="spinner" /> : <><IconEdit /> Apply</>}
            </button>
          </div>

          <div className="demo-prompt-suggestions">
            <div className="demo-suggestion-label"><IconSparkle /> Design prompts for Owl</div>
            <div className="demo-suggestion-list">
              {DESIGN_PROMPTS.map((p) => (
                <button key={p} type="button" onClick={() => useDesignPrompt(p)}>
                  {p}
                </button>
              ))}
            </div>
          </div>

          <div className="demo-actions">
            {html && (
              <>
                <button className="btn btn-secondary btn-sm" onClick={() => { const w = window.open('', '_blank'); w.document.write(html); }}>
                  <IconExternal /> Open in Tab
                </button>
                <button className="btn btn-secondary btn-sm" onClick={() => downloadDemo()}>
                  <IconDownload /> Download Version
                </button>
              </>
            )}
          </div>
        </div>
      </div>
    </section>
  )
}
