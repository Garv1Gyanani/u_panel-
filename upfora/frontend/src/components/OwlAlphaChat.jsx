import { useState, useEffect, useRef } from 'react'
import { IconOwl, IconSend, IconEye, IconPlus, IconZap, IconChart, IconCode, IconSearch, IconArrowRight, IconTrash, IconPlus as IconNewChat } from './Icons'

function extractHtml(text) {
  if (!text) return null
  
  const htmlBlock = text.match(/```html\r?\n([\s\S]*?)```/i)
  if (htmlBlock) return htmlBlock[1].trim()
  
  const anyBlock = text.match(/```\r?\n([\s\S]*?)```/)
  if (anyBlock) {
    const content = anyBlock[1].trim()
    if (/^<!DOCTYPE|^<html|^<div/i.test(content)) return content
  }
  
  const rawHtml = text.match(/((?:<!DOCTYPE\s*html|<\s*html)[\s\S]*)/i)
  if (rawHtml) return rawHtml[1].trim()
  
  return null
}

const QUICK_PROMPTS = [
  { icon: <IconZap />, label: 'Run full audit', prompt: 'Run a full audit on this business including digital presence, customer sentiment, SEO, and conversion rate.' },
  { icon: <IconChart />, label: 'Find opportunities', prompt: 'Analyze this business and suggest 4 high-impact revenue opportunities with estimated impact.' },
  { icon: <IconCode />, label: 'Generate demo site', prompt: 'Create a complete, modern, premium single-page HTML demo website for this business.' },
  { icon: <IconSearch />, label: 'Scrape Google Maps', prompt: 'Find and analyze this business using a Google Maps link. Paste a Google Maps URL if you have one.' },
]

export default function OwlAlphaChat({ currentBusinessId, onShowDemo, onBusinessCreated }) {
  const [conversations, setConversations] = useState([])
  const [currentConvId, setCurrentConvId] = useState(null)
  const [messages, setMessages] = useState([
    { role: 'assistant', content: "Hello. I'm Owl Alpha, your AI business analyst. I can audit websites, detect revenue opportunities, generate HTML demo sites, and create outreach proposals. How can I help?" }
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [selectedModel, setSelectedModel] = useState('owl')
  const [biz, setBiz] = useState(null)
  const [showHistory, setShowHistory] = useState(true)
  const containerRef = useRef(null)

  useEffect(() => {
    if (containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight
    }
  }, [messages])

  useEffect(() => {
    if (!currentBusinessId) { setBiz(null); return }
    fetch(`/api/businesses/${currentBusinessId}`)
      .then(r => r.json())
      .then(setBiz)
      .catch(() => setBiz(null))
  }, [currentBusinessId])

  useEffect(() => {
    loadConversations()
  }, [currentBusinessId])

  const loadConversations = async () => {
    const url = currentBusinessId ? `/api/chat/conversations?business_id=${currentBusinessId}` : '/api/chat/conversations'
    const res = await fetch(url)
    const data = await res.json()
    setConversations(data)
  }

  const loadMessages = async (convId) => {
    const res = await fetch(`/api/chat/conversations/${convId}/messages`)
    const data = await res.json()
    setMessages(data)
    setCurrentConvId(convId)
    setShowHistory(false)
  }

  const startNewChat = () => {
    setMessages([
      { role: 'assistant', content: "Hello. I'm Owl Alpha, your AI business analyst. I can audit websites, detect revenue opportunities, generate HTML demo sites, and create outreach proposals. How can I help?" }
    ])
    setCurrentConvId(null)
  }

  const deleteConversation = async (e, convId) => {
    e.stopPropagation()
    await fetch(`/api/chat/conversations/${convId}`, { method: 'DELETE' })
    loadConversations()
    if (currentConvId === convId) startNewChat()
  }

  const sendMessage = async (text = input) => {
    if (!text.trim() || loading) return

    const userMsg = { role: 'user', content: text }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    setLoading(true)

    try {
      const payload = {
        messages: [userMsg],
        model: selectedModel,
        currentBusinessId,
      }
      if (currentConvId) payload.conversation_id = currentConvId

      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      const data = await res.json()

      if (data.reply) {
        setMessages(prev => [...prev, { role: 'assistant', content: data.reply, business_id: data.business_id, response_time: data.response_time }])
        if (data.conversation_id && !currentConvId) {
          setCurrentConvId(data.conversation_id)
          loadConversations()
        }
        if (data.business_id && data.business_id !== currentBusinessId && onBusinessCreated) {
          setTimeout(() => onBusinessCreated(data.business_id), 500)
        }
      } else if (data.error) {
        setMessages(prev => [...prev, { role: 'assistant', content: `Error: ${data.error}` }])
      }
    } catch (e) {
      setMessages(prev => [...prev, { role: 'assistant', content: `Network error: ${e.message}` }])
    }
    setLoading(false)
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  const formatTime = () => {
    const now = new Date()
    return now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  const formatDate = (dateStr) => {
    if (!dateStr) return ''
    const d = new Date(dateStr)
    const now = new Date()
    const diff = now - d
    if (diff < 60000) return 'Just now'
    if (diff < 3600000) return `${Math.floor(diff/60000)}m ago`
    if (diff < 86400000) return `${Math.floor(diff/3600000)}h ago`
    return d.toLocaleDateString([], { month: 'short', day: 'numeric' })
  }

  return (
    <section className="fade-in" style={{ height: '100%' }}>
      <div className="chat-layout">
        {showHistory && (
          <div className="chat-history-sidebar">
            <div className="sidebar-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <span className="sidebar-brand-icon"><IconOwl /></span>
                <strong>Owl Alpha</strong>
              </div>
              <button className="btn btn-primary btn-sm" onClick={startNewChat} title="New Chat">
                <IconNewChat />
              </button>
            </div>
            <div className="sidebar-section-label">Recent Chats</div>
            <div className="conversation-list">
              {conversations.map(conv => (
                <div
                  key={conv.id}
                  className={`conversation-item ${currentConvId === conv.id ? 'active' : ''}`}
                  onClick={() => loadMessages(conv.id)}
                >
                  <div className="conv-title">
                    <span className="conv-name">{conv.title || 'Untitled Chat'}</span>
                    <button
                      className="conv-delete"
                      onClick={(e) => deleteConversation(e, conv.id)}
                      title="Delete"
                    >
                      <IconTrash />
                    </button>
                  </div>
                  <div className="conv-meta">
                    {conv.business_name && <span className="conv-biz">{conv.business_name}</span>}
                    {conv.message_count > 0 && <span className="conv-count">{conv.message_count} msgs · {formatDate(conv.updated_at)}</span>}
                    {conv.message_count === 0 && <span className="conv-count">{formatDate(conv.created_at)}</span>}
                  </div>
                </div>
              ))}
              {conversations.length === 0 && (
                <div className="conv-empty">No conversations yet. Start a new chat to begin.</div>
              )}
            </div>
          </div>
        )}

        <div className="chat-main">
          <div className="owl-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%', paddingBottom: '1rem', borderBottom: '1px solid var(--border)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <button className="btn btn-ghost btn-sm" onClick={() => setShowHistory(!showHistory)} title="Toggle History">
                <svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d="M3 10h14"/><path d="M7 6l-4 4 4 4"/><path d="M17 14l4-4-4-4"/></svg>
              </button>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <div className="avatar" style={{ background: 'linear-gradient(135deg, var(--primary), var(--accent))', width: '42px', height: '42px', fontSize: '1.1rem' }}>
                  <IconOwl />
                </div>
                <div>
                  <h2 style={{ margin: 0, fontSize: '1.2rem' }}>Owl Alpha</h2>
                  <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--text-muted)' }}>AI Workspace · OpenClaw Powered</p>
                </div>
              </div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', fontWeight: 500 }}>Model:</span>
              <select
                value={selectedModel}
                onChange={e => setSelectedModel(e.target.value)}
                disabled={loading}
                style={{
                  padding: '0.4rem 0.75rem',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border)',
                  background: 'var(--bg-surface)',
                  color: 'var(--text-main)',
                  fontSize: '0.85rem',
                  fontWeight: 500,
                  outline: 'none',
                  cursor: 'pointer'
                }}
              >
                <option value="owl">Owl Alpha</option>
                <option value="north-mini">North Mini Code</option>
                <option value="laguna-m">Laguna-M</option>
                <option value="laguna-xs">Laguna-XS</option>
              </select>
            </div>
          </div>

          {biz && (
            <div className="chat-context-banner">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.35rem' }}>
                <IconChart />
                <strong>{biz.name}</strong>
                <span className="badge badge-info" style={{ fontSize: '0.7rem' }}>{biz.industry}</span>
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                {biz.website && <span>🌐 {biz.website}</span>}
                {biz.website && biz.health !== undefined && <span style={{ margin: '0 0.5rem' }}>·</span>}
                {biz.health !== undefined && <span>Health: {biz.health}/100</span>}
              </div>
            </div>
          )}

          <div className="chat-history" ref={containerRef}>
            {!currentConvId && messages.length > 0 && (
              <div className="chat-welcome">
                <div className="welcome-title">How can I help you today?</div>
                <div className="suggestion-list">
                  {QUICK_PROMPTS.map((q, i) => (
                    <button key={i} className="suggestion-chip" onClick={() => sendMessage(q.prompt)} disabled={loading}>
                      <span className="suggestion-icon">{q.icon}</span>
                      {q.label}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((msg, i) => {
              const html = msg.role === 'assistant' ? extractHtml(msg.content) : null
              const displayContent = html
                ? msg.content.replace(/```html[\s\S]*?```/g, '').replace(/```[\s\S]*?```/g, '').trim()
                : msg.content
              if (!displayContent && !html && !msg.response_time) return null
              return (
                <div key={i} className={`message-row ${msg.role === 'user' ? 'msg-user-row' : 'msg-ai-row'}`}>
                  <div className={`message ${msg.role === 'user' ? 'msg-user' : 'msg-ai'}`}>
                    <div className="message-content">{displayContent || msg.content}</div>
                    <div className="message-meta">
                      {msg.response_time && <span className="message-time">{msg.response_time}s</span>}
                      {msg.created_at && <span className="message-time">{formatDate(msg.created_at)}</span>}
                    </div>
                  </div>
                  {html && (
                    <div style={{ marginLeft: '1.5rem', marginTop: '0.35rem' }}>
                      <button className="btn btn-primary btn-sm" onClick={() => onShowDemo(html)}>
                        <IconEye /> Preview Website
                      </button>
                    </div>
                  )}
                  {msg.business_id && (
                    <div style={{ marginLeft: '1.5rem', marginTop: '0.35rem' }}>
                      <button className="btn btn-secondary btn-sm" onClick={() => onBusinessCreated && onBusinessCreated(msg.business_id)}>
                        <IconArrowRight /> View Business
                      </button>
                    </div>
                  )}
                </div>
              )
            })}
            {loading && (
              <div className="message-row msg-ai-row">
                <div className="message msg-ai" style={{ padding: '0.85rem 1.25rem' }}>
                  <div className="typing-indicator">
                    <span></span><span></span><span></span>
                  </div>
                </div>
              </div>
            )}
          </div>

          {currentConvId && messages.filter(m => m.role === 'user').length <= 1 && (
            <div className="chat-suggestions">
              <div className="suggestion-label">Quick actions</div>
              <div className="suggestion-list">
                {QUICK_PROMPTS.map((q, i) => (
                  <button key={i} className="suggestion-chip" onClick={() => sendMessage(q.prompt)} disabled={loading}>
                    <span className="suggestion-icon">{q.icon}</span>
                    {q.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="chat-input-area">
            <input
              type="text"
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={biz ? `Ask about ${biz.name}...` : "Ask Owl Alpha anything..."}
            />
            <button className="btn btn-primary" onClick={() => sendMessage()} disabled={loading || !input.trim()}>
              <IconSend />
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}
