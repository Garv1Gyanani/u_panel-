import { useState, useEffect } from 'react'
import { IconChart, IconLightning, IconStar, IconEye } from './Icons'

export default function Dashboard({ onBusinessClick }) {
  const [businesses, setBusinesses] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    fetch('/api/businesses')
      .then(r => r.json())
      .then(data => {
        setBusinesses(data)
        setLoading(false)
      })
      .catch(() => setLoading(false))
  }, [])

  const stats = [
    { icon: <IconLightning />, bg: 'linear-gradient(135deg, #6366F1, #8B5CF6)', label: 'Opportunities Detected', value: loading ? '...' : businesses.reduce((s, b) => s + b.opps, 0), trend: '+12% vs last week', up: true },
    { icon: <IconStar />, bg: 'linear-gradient(135deg, #F59E0B, #F97316)', label: 'Potential Revenue Impact', value: '$1.2M', trend: '+5% vs last week', up: true },
    { icon: <IconChart />, bg: 'linear-gradient(135deg, #10B981, #059669)', label: 'Audit Health Score', value: loading ? '...' : (businesses.length > 0 ? Math.round(businesses.reduce((s, b) => s + b.health, 0) / businesses.length) + '/100' : '0/100'), trend: 'Needs attention', up: false },
    { icon: <IconEye />, bg: 'linear-gradient(135deg, #0EA5E9, #3B82F6)', label: 'Businesses Tracked', value: loading ? '...' : businesses.length, trend: 'Active portfolio', up: true },
  ]

  return (
    <section className="fade-in">
      <div className="dashboard-header">
        <div>
          <h1>Overview</h1>
          <p>Active Portfolio</p>
        </div>
        <button className="btn btn-primary btn-sm" onClick={() => {}}>Export Report</button>
      </div>

      <div className="dashboard-grid">
        {stats.map((s, i) => (
          <div className="stat-card" key={i}>
            <div className="stat-icon" style={{ background: s.bg }}>{s.icon}</div>
            <h3>{s.label}</h3>
            <div className="value">{s.value}</div>
            <div className={`trend ${s.up ? 'up' : 'down'}`}>
              {s.up ? '↑' : '↓'} {s.trend}
            </div>
          </div>
        ))}
      </div>

      <div className="section-title">
        <span>Monitored Businesses</span>
        <span className="section-subtitle">{loading ? '...' : businesses.length} total</span>
      </div>

      <div className="table-container">
        <table className="business-table">
          <thead>
            <tr>
              <th>Business Name</th>
              <th>Industry</th>
              <th>Status</th>
              <th>Health Score</th>
              <th>Open Opps</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              Array.from({ length: 4 }).map((_, i) => (
                <tr key={i}>
                  <td>
                    <div className="skeleton skeleton-title" style={{ width: '150px' }} />
                    <div className="skeleton skeleton-text" style={{ width: '100px', marginTop: '0.25rem' }} />
                  </td>
                  <td>
                    <div className="skeleton skeleton-text" style={{ width: '80px', margin: 0 }} />
                  </td>
                  <td>
                    <div className="skeleton" style={{ width: '60px', height: '1.25rem', borderRadius: 'var(--radius-full)' }} />
                  </td>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <div className="skeleton" style={{ height: '8px', width: '60px', borderRadius: 'var(--radius-full)' }} />
                      <div className="skeleton skeleton-text" style={{ width: '30px', margin: 0 }} />
                    </div>
                  </td>
                  <td>
                    <div className="skeleton skeleton-text" style={{ width: '20px', margin: 0 }} />
                  </td>
                  <td>
                    <div className="skeleton" style={{ width: '40px', height: '1.75rem', borderRadius: 'var(--radius-sm)' }} />
                  </td>
                </tr>
              ))
            ) : (
              businesses.map(biz => {
                let badgeClass = 'badge-low'
                if (biz.health < 50) badgeClass = 'badge-high'
                else if (biz.health < 80) badgeClass = 'badge-med'

                return (
                  <tr key={biz.id} onClick={() => onBusinessClick(biz.id)}>
                    <td>
                      <div className="business-name">{biz.name}</div>
                      <div className="business-url">{biz.website || `${biz.name.toLowerCase().replace(/\s/g, '')}.com`}</div>
                    </td>
                    <td>{biz.industry}</td>
                    <td><span className={`badge ${badgeClass}`}>{biz.status}</span></td>
                    <td>
                      <div className="health-bar">
                        <div className="health-bar-track">
                          <div
                            className="health-bar-fill"
                            style={{
                              width: `${biz.health}%`,
                              background: biz.health < 50 ? 'var(--danger)' : 'var(--success)'
                            }}
                          />
                        </div>
                        <span>{biz.health}/100</span>
                      </div>
                    </td>
                    <td>{biz.opps}</td>
                    <td>
                      <button
                        className="btn btn-ghost btn-sm"
                        onClick={(e) => { e.stopPropagation(); onBusinessClick(biz.id) }}
                      >
                        View
                      </button>
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
