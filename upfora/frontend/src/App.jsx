import { useState } from 'react'
import Sidebar from './components/Sidebar'
import Header from './components/Header'
import Dashboard from './components/Dashboard'
import BusinessDetail from './components/BusinessDetail'
import OwlAlphaChat from './components/OwlAlphaChat'
import AddBusinessModal from './components/AddBusinessModal'
import DemoPreview from './components/DemoPreview'
import './App.css'

export default function App() {
  const [view, setView] = useState('dashboard')
  const [prevView, setPrevView] = useState(null)
  const [currentBusinessId, setCurrentBusinessId] = useState(null)
  const [showAddModal, setShowAddModal] = useState(false)
  const [adhocHtml, setAdhocHtml] = useState(null)

  const navigateTo = (v) => {
    setPrevView(view)
    setView(v)
    if (v === 'dashboard') setCurrentBusinessId(null)
  }

  const openBusinessDetail = (id) => {
    setPrevView(view)
    setCurrentBusinessId(id)
    setView('business-detail')
  }

  const showDemo = (html) => {
    setPrevView(view)
    setAdhocHtml(html)
    setView('demo-preview')
  }

  return (
    <div id="app">
      <Sidebar
        currentView={view}
        onNavigate={navigateTo}
        onAddBusiness={() => setShowAddModal(true)}
      />
      <main className="main-content">
        <Header onNewAudit={() => setShowAddModal(true)} />
        <div className="view-container">
          {view === 'dashboard' && (
            <Dashboard onBusinessClick={openBusinessDetail} />
          )}
          {view === 'business-detail' && currentBusinessId && (
            <BusinessDetail
              businessId={currentBusinessId}
              onBack={() => navigateTo('dashboard')}
              onShowDemo={showDemo}
            />
          )}
          {view === 'owl-alpha' && (
            <OwlAlphaChat
              currentBusinessId={currentBusinessId}
              onShowDemo={showDemo}
              onBusinessCreated={(id) => {
                setCurrentBusinessId(id)
                setPrevView(view)
                setView('business-detail')
              }}
            />
          )}
          {view === 'demo-preview' && (
            <DemoPreview
              businessId={currentBusinessId}
              initialHtml={adhocHtml}
              onBack={() => navigateTo(prevView || 'dashboard')}
            />
          )}
        </div>
      </main>
      {showAddModal && (
        <AddBusinessModal
          onClose={() => setShowAddModal(false)}
          onCreated={(id) => {
            setShowAddModal(false)
            openBusinessDetail(id)
          }}
        />
      )}
    </div>
  )
}
