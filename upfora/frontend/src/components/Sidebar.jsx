import { IconChart, IconPlus, IconOwl } from './Icons'

export default function Sidebar({ currentView, onNavigate, onAddBusiness }) {
  return (
    <nav className="sidebar">
      <div className="brand">
        <span className="brand-mark">A</span> Upfora
      </div>

      <div className="sidebar-section-label">Main</div>
      <ul className="nav-menu">
        <li
          className={`nav-item ${currentView === 'dashboard' ? 'active' : ''}`}
          onClick={() => onNavigate('dashboard')}
        >
          <span className="nav-icon"><IconChart /></span> Dashboard
        </li>
        <li className="nav-item" onClick={onAddBusiness}>
          <span className="nav-icon"><IconPlus /></span> Add Business
        </li>
      </ul>

      <div className="sidebar-divider" />
      <div className="sidebar-section-label">AI Workspace</div>
      <ul className="nav-menu">
        <li
          className={`nav-item ${currentView === 'owl-alpha' ? 'active' : ''}`}
          onClick={() => onNavigate('owl-alpha')}
        >
          <span className="nav-icon"><IconOwl /></span> Owl Alpha
        </li>
      </ul>

      <div className="user-profile">
        <div className="avatar">JS</div>
        <div>
          <div className="user-name">John Smith</div>
          <div className="user-role">Lead Analyst</div>
        </div>
      </div>
    </nav>
  )
}
