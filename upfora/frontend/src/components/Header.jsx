import { IconSearch, IconPlus } from './Icons'

export default function Header({ onNewAudit }) {
  return (
    <header>
      <div className="search-bar">
        <span className="search-icon"><IconSearch /></span>
        <input type="text" placeholder="Search businesses, opportunities..." />
      </div>
      <div className="header-actions">
        <button className="btn btn-secondary">Notifications</button>
        <button className="btn btn-primary" onClick={onNewAudit}><IconPlus /> New Audit</button>
      </div>
    </header>
  )
}
