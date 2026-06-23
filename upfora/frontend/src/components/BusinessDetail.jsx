import { useState, useEffect } from 'react'
import { IconLightning, IconEye, IconChart, IconAlert, IconClock, IconChat, IconBack, IconPlus, IconHistory } from './Icons'
import DemoPreview from './DemoPreview'

const TABS = ['audit', 'reviews', 'opportunities', 'outreach', 'history', 'demos']

export default function BusinessDetail({ businessId, onBack, onShowDemo }) {
  const [biz, setBiz] = useState(null)
  const [activeTab, setActiveTab] = useState('audit')
  const [scores, setScores] = useState(null)
  const [findings, setFindings] = useState([])
  const [opportunities, setOpportunities] = useState([])
  const [loading, setLoading] = useState(false)
  const [demoLoading, setDemoLoading] = useState(false)

  useEffect(() => {
    let intervalId;

    const fetchAll = () => {
      fetch(`/api/businesses/${businessId}`)
        .then(r => r.json())
        .then(data => {
          setBiz(data)
          if (data.status !== 'New') {
            clearInterval(intervalId)
          }
        })

      fetch(`/api/businesses/${businessId}/audit`)
        .then(r => r.json())
        .then(data => {
          if (data.scores && Object.keys(data.scores).length > 0) {
            setScores(data.scores)
            setFindings(data.findings)
          }
        })

      fetch(`/api/businesses/${businessId}/opportunities`)
        .then(r => r.json())
        .then(setOpportunities)
    }

    fetchAll()

    // Poll every 2.5 seconds to check if background audit completes
    intervalId = setInterval(fetchAll, 2500)

    return () => clearInterval(intervalId)
  }, [businessId])

  const runAudit = async () => {
    setLoading(true)
    const res = await fetch(`/api/businesses/${businessId}/audit`, { method: 'POST' })
    const data = await res.json()
    setScores(data.scores)
    setFindings(data.findings)
    setLoading(false)

    await fetch(`/api/businesses/${businessId}/opportunities/generate`, { method: 'POST' })
    const oppRes = await fetch(`/api/businesses/${businessId}/opportunities`)
    const oppData = await oppRes.json()
    setOpportunities(oppData)

    const bizRes = await fetch(`/api/businesses/${businessId}`)
    setBiz(await bizRes.json())
  }

  const generateDemo = async () => {
    setDemoLoading(true)
    try {
      const res = await fetch(`/api/businesses/${businessId}/demo/generate`, { method: 'POST' })
      const data = await res.json()
      if (data.html) {
        setActiveTab('demos')
      }
    } catch (e) {
      alert('Failed to generate demo: ' + e.message)
    }
    setDemoLoading(false)
  }

  if (!biz) return <div className="fade-in"><div className="spinner" /></div>

  const getBadgeClass = (health) => {
    if (health < 50) return 'badge-high'
    if (health < 80) return 'badge-med'
    return 'badge-low'
  }

  const findingIcons = { alert: <IconAlert />, clock: <IconClock />, chat: <IconChat />, chart: <IconChart /> }

  return (
    <section className="fade-in" style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ marginBottom: '1rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <button className="btn btn-ghost" onClick={onBack}>
          <IconBack /> Back to List
        </button>
      </div>

      <div className="biz-detail-header">
        <div style={{ flex: 1 }}>
          <div className="biz-name">{biz.name}</div>
          <div className="biz-meta">
            <span>{biz.industry}</span>
            <span className={`badge ${getBadgeClass(biz.health)}`}>
              {biz.health >= 50 ? 'High Potential' : 'Needs Attention'}
            </span>
            <span>{biz.website}</span>
          </div>
        </div>
        <button className="btn btn-primary" onClick={runAudit} disabled={loading}>
          {loading ? <div className="spinner" /> : <><IconLightning /> Run Audit</>}
        </button>
      </div>

      <div className="workflow-tabs">
        {TABS.map((tab, i) => (
          <div
            key={tab}
            className={`workflow-tab ${activeTab === tab ? 'active' : ''}`}
            onClick={() => setActiveTab(tab)}
          >
            <span className="tab-number">{i + 1}.</span>
            {tab.charAt(0).toUpperCase() + tab.slice(1)}
          </div>
        ))}
      </div>

      {/* TAB: Audit */}
      {activeTab === 'audit' && (
        <div id="tab-audit" style={{ overflowY: 'auto' }}>
          {loading ? (
            <>
              <div className="audit-grid">
                {Array.from({ length: 4 }).map((_, i) => (
                  <div className="skeleton-card" key={i}>
                    <div className="skeleton" style={{ width: '90px', height: '90px', borderRadius: '50%', margin: '0 auto 0.85rem' }} />
                    <div className="skeleton skeleton-text" style={{ width: '70%', margin: '0 auto' }} />
                  </div>
                ))}
              </div>
              <div style={{ marginTop: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div className="skeleton-card" style={{ padding: '2rem' }}>
                  <div className="skeleton skeleton-title" style={{ width: '25%' }} />
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', marginTop: '1rem' }}>
                    <div className="skeleton skeleton-text" style={{ width: '90%' }} />
                    <div className="skeleton skeleton-text" style={{ width: '80%' }} />
                    <div className="skeleton skeleton-text" style={{ width: '85%' }} />
                  </div>
                </div>
              </div>
            </>
          ) : !scores ? (
            <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--text-muted)' }}>
              Audit this business to uncover insights and opportunities.
            </div>
          ) : (
            <>
              <div className="audit-grid">
                {Object.entries(scores).map(([label, score]) => {
                  const offset = 283 - (283 * score) / 100
                  const color = score < 50 ? 'var(--danger)' : score < 80 ? 'var(--warning)' : 'var(--success)'
                  return (
                    <div className="audit-score-card" key={label}>
                      <div className="score-circle">
                        <svg width="102" height="102" viewBox="0 0 102 102">
                          <circle cx="51" cy="51" r="45" className="score-bg" />
                          <circle cx="51" cy="51" r="45" className="score-val" style={{ strokeDashoffset: offset, stroke: color }} />
                        </svg>
                        <span>{score}</span>
                      </div>
                      <h4>{label}</h4>
                    </div>
                  )
                })}
              </div>

              <div style={{ display: 'flex', gap: '0.75rem', marginBottom: '1.5rem' }}>
                <button className="btn btn-primary" onClick={generateDemo} disabled={demoLoading}>
                  {demoLoading ? <div className="spinner" /> : <><IconEye /> Generate Demo Website</>}
                </button>
                <button className="btn btn-secondary" onClick={runAudit} disabled={loading}>
                  {loading ? <div className="spinner" /> : 'Re-run Audit'}
                </button>
              </div>

              {findings.length > 0 && (
                <div className="audit-findings">
                  <h3>Key Findings</h3>
                  {findings.map((f, i) => (
                    <div className="finding-item" key={i}>
                      <div className={`finding-icon finding-${f.type}`}>
                        {findingIcons[f.icon] || <IconChart />}
                      </div>
                      <div>
                        <div style={{ fontWeight: 600 }}>{f.title}</div>
                        <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{f.detail}</div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* TAB: Reviews */}
      {activeTab === 'reviews' && (
        <div id="tab-reviews" style={{ overflowY: 'auto' }}>
          {(!biz.reviews_list || JSON.parse(biz.reviews_list).length === 0) && (
            <div style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '3rem' }}>
              No reviews scraped for this business. Pasting a Google Maps link in Chat will scrape reviews automatically.
            </div>
          )}
          {biz.reviews_list && JSON.parse(biz.reviews_list).length > 0 && (
            <div className="reviews-container-tab" style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '1rem 0' }}>
              {JSON.parse(biz.reviews_list).map((r, i) => (
                <div key={i} className="review-item-card" style={{
                  padding: '1.25rem',
                  borderRadius: '12px',
                  background: 'rgba(255, 255, 255, 0.03)',
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.5rem'
                }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                      {r.author.replace(/Local Guide.*/, '').trim()}
                    </div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>{r.date}</div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                    {Array.from({ length: parseInt(r.rating) || 5 }).map((_, idx) => (
                      <span key={idx} style={{ color: '#F59E0B', fontSize: '1.1rem' }}>★</span>
                    ))}
                    {Array.from({ length: 5 - (parseInt(r.rating) || 5) }).map((_, idx) => (
                      <span key={idx} style={{ color: '#4B5563', fontSize: '1.1rem' }}>★</span>
                    ))}
                    <span style={{ marginLeft: '0.5rem', fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                      {r.rating}/5 stars
                    </span>
                  </div>
                  {r.text && (
                    <p style={{
                      margin: '0.5rem 0 0 0',
                      fontSize: '0.92rem',
                      lineHeight: '1.5',
                      color: 'var(--text-secondary)'
                    }}>
                      {r.text}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB: Opportunities */}
      {activeTab === 'opportunities' && (
        <div id="tab-opportunities" style={{ overflowY: 'auto' }}>
          {loading ? (
            <div className="opp-grid">
              {Array.from({ length: 4 }).map((_, i) => (
                <div className="skeleton-card" key={i}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                    <div className="skeleton skeleton-text" style={{ width: '60px' }} />
                    <div className="skeleton skeleton-text" style={{ width: '50px' }} />
                  </div>
                  <div className="skeleton skeleton-title" style={{ width: '80%' }} />
                  <div className="skeleton skeleton-text" />
                  <div className="skeleton skeleton-text" style={{ width: '90%' }} />
                  <div style={{ display: 'flex', gap: '1rem', marginTop: '0.75rem' }}>
                    <div className="skeleton skeleton-text" style={{ width: '40%' }} />
                    <div className="skeleton skeleton-text" style={{ width: '40%' }} />
                  </div>
                </div>
              ))}
            </div>
          ) : opportunities.length === 0 ? (
            <div style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '3rem' }}>
              Run an audit to detect opportunities.
            </div>
          ) : (
            <div className="opp-grid">
              {opportunities.map((opp, i) => (
                <div className="opp-card" key={opp.id || i}>
                  <div className="opp-header">
                    <span className="opp-type">{opp.type}</span>
                    <span className="opp-impact">{opp.impact}</span>
                  </div>
                  <h3 className="opp-title">{opp.title}</h3>
                  <p className="opp-desc">{opp.description}</p>
                  <div className="opp-meta">
                    <span>Effort: {opp.effort}</span>
                    <span>Confidence: {opp.confidence}</span>
                  </div>
                  <div className="opp-actions">
                    <button className="btn btn-primary btn-sm" style={{ flex: 1 }} onClick={() => setActiveTab('outreach')}>
                      Generate Proposal
                    </button>
                    <button className="btn btn-secondary btn-sm">Details</button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB: Outreach */}
      {activeTab === 'outreach' && (
        <OutreachTab businessId={businessId} businessName={biz.name} />
      )}

      {/* TAB: History */}
      {activeTab === 'history' && (
        <HistoryTab businessId={businessId} />
      )}

      {/* TAB: Demos */}
      {activeTab === 'demos' && (
        <div id="tab-demos" style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
          <DemoPreview businessId={businessId} onBack={() => setActiveTab('audit')} />
        </div>
      )}
    </section>
  )
}

function OutreachTab({ businessId, businessName }) {
  const [campaigns, setCampaigns] = useState([])
  const [activeCampaign, setActiveCampaign] = useState(null)
  const [subject, setSubject] = useState('')
  const [content, setContent] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    fetch(`/api/businesses/${businessId}/campaigns`)
      .then(r => r.json())
      .then(data => {
        setCampaigns(data)
        if (data.length > 0) {
          setActiveCampaign(data[0])
          setSubject(data[0].subject)
          setContent(data[0].content)
        }
      })
  }, [businessId])

  const saveCampaign = async () => {
    const res = await fetch(`/api/businesses/${businessId}/campaigns`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ subject, content }),
    })
    const saved = await res.json()
    setCampaigns(prev => [saved, ...prev])
    setActiveCampaign(saved)
  }

  const generateContent = async () => {
    setLoading(true)
    setSubject('Owl Alpha is drafting an optimal subject line...')
    setContent('Owl Alpha is analyzing the audit results, opportunities, and user sentiment to write a highly converting, personalized outreach email...\n\nThis typically takes 10-15 seconds. Please do not close the tab.')
    try {
      const res = await fetch(`/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: [{
            role: 'user',
            content: `Write a professional outreach email for ${businessName}. Include a compelling subject line and body.`
          }]
        }),
      })
      const data = await res.json()
      if (data.reply) {
        const lines = data.reply.split('\n')
        const subj = lines.find(l => l.toLowerCase().includes('subject:'))
        if (subj) {
          setSubject(subj.replace(/subject:/i, '').trim())
          setContent(lines.filter(l => !l.toLowerCase().includes('subject:')).join('\n').trim())
        } else {
          setSubject(`Outreach proposal for ${businessName}`)
          setContent(data.reply)
        }
      } else if (data.error) {
        alert('AI Generation error: ' + data.error)
        setSubject('')
        setContent('')
      }
    } catch (e) {
      alert('Failed to generate outreach email: ' + e.message)
      console.error('Failed to generate content', e)
      setSubject('')
      setContent('')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div id="tab-outreach" style={{ flex: 1, overflow: 'auto' }}>
      <div className="outreach-layout">
        <div className="outreach-list">
          <h4>Campaigns</h4>
          {campaigns.map((c, i) => (
            <div
              key={c.id || i}
              className={`outreach-item ${activeCampaign?.id === c.id ? 'active' : ''}`}
              onClick={() => { setActiveCampaign(c); setSubject(c.subject); setContent(c.content) }}
            >
              <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>{c.subject || 'Untitled'}</div>
              <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>{c.status}</div>
            </div>
          ))}
          {campaigns.length === 0 && (
            <div style={{ padding: '0.75rem', color: 'var(--text-muted)', fontSize: '0.85rem' }}>No campaigns yet.</div>
          )}
        </div>
        <div className="outreach-editor">
          <div className="editor-field">
            <label>Subject Line</label>
            <input type="text" value={subject} onChange={e => setSubject(e.target.value)}
              placeholder="Enter campaign subject..." />
          </div>
          <div className="editor-field">
            <label>Email Content</label>
            <textarea value={content} onChange={e => setContent(e.target.value)} placeholder="Write your outreach message..." />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <button className="btn btn-secondary btn-sm" onClick={generateContent} disabled={loading}>
              {loading ? <div className="spinner" /> : <><IconLightning /> AI Generate</>}
            </button>
            <div style={{ display: 'flex', gap: '0.75rem' }}>
              <button className="btn btn-secondary" onClick={saveCampaign}>Save Draft</button>
              <button className="btn btn-primary">Send</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function HistoryTab({ businessId }) {
  const [entries, setEntries] = useState([])

  useEffect(() => {
    fetch(`/api/businesses/${businessId}/history`)
      .then(r => r.json())
      .then(setEntries)
  }, [businessId])

  return (
    <div id="tab-history" style={{ overflow: 'auto' }}>
      <div className="table-container">
        <table className="business-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Action</th>
              <th>Result</th>
              <th>User</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((e, i) => (
              <tr key={i}>
                <td>{e.date}</td>
                <td>{e.action}</td>
                <td>{e.result}</td>
                <td>{e.user}</td>
              </tr>
            ))}
            {entries.length === 0 && (
              <tr><td colSpan="4" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>No history yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
