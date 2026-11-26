import { fetchEventSource } from '@microsoft/fetch-event-source'
import { useEffect, useRef, useState } from 'react'
import { API_BASE, tokens } from '../api/client'

interface Msg { role: 'user' | 'assistant'; content: string }

export default function Chat() {
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const endRef = useRef<HTMLDivElement>(null)
  const abortRef = useRef<AbortController | null>(null)

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  async function send(e: React.FormEvent) {
    e.preventDefault()
    if (!input.trim() || sending) return
    const userMsg: Msg = { role: 'user', content: input }
    setMessages(m => [...m, userMsg, { role: 'assistant', content: '' }])
    setInput('')
    setSending(true)
    const ctrl = new AbortController()
    abortRef.current = ctrl

    try {
      await fetchEventSource(`${API_BASE}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${tokens.access}`,
        },
        body: JSON.stringify({
          message: userMsg.content,
          conversation_id: conversationId,
          stream: true,
        }),
        signal: ctrl.signal,
        openWhenHidden: true,
        onmessage(ev) {
          if (ev.event === 'meta') {
            try {
              const meta = JSON.parse(ev.data)
              if (meta.conversation_id) setConversationId(meta.conversation_id)
            } catch { /* ignore */ }
          } else if (ev.event === 'token') {
            setMessages(m => {
              const copy = [...m]
              const last = copy[copy.length - 1]
              if (last && last.role === 'assistant') {
                copy[copy.length - 1] = { ...last, content: last.content + ev.data }
              }
              return copy
            })
          } else if (ev.event === 'error') {
            setMessages(m => {
              const copy = [...m]
              const last = copy[copy.length - 1]
              if (last && last.role === 'assistant') {
                copy[copy.length - 1] = { ...last, content: `[error] ${ev.data}` }
              }
              return copy
            })
          }
        },
        onerror(err) { throw err },
      })
    } catch (err) {
      console.error(err)
    } finally {
      setSending(false)
      abortRef.current = null
    }
  }

  function newChat() {
    abortRef.current?.abort()
    setConversationId(null)
    setMessages([])
  }

  return (
    <div className="flex h-[calc(100vh-10rem)] flex-col">
      <div className="mb-3 flex items-center justify-between">
        <h1 className="text-xl font-semibold">Chat with your transcriptions</h1>
        <button className="btn-secondary" onClick={newChat}>New chat</button>
      </div>
      <div className="card flex-1 overflow-y-auto">
        {messages.length === 0 && (
          <p className="text-sm text-slate-500">Ask about anything in your transcriptions. The assistant retrieves relevant excerpts and cites timestamps.</p>
        )}
        <div className="space-y-4">
          {messages.map((m, i) => (
            <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[80%] whitespace-pre-wrap rounded-lg px-4 py-2 text-sm ${m.role === 'user' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-900'}`}>
                {m.content || <span className="opacity-60">…</span>}
              </div>
            </div>
          ))}
          <div ref={endRef} />
        </div>
      </div>
      <form onSubmit={send} className="mt-3 flex gap-2">
        <input
          className="input flex-1"
          placeholder="Ask a question…"
          value={input}
          onChange={e => setInput(e.target.value)}
          disabled={sending}
        />
        <button className="btn-primary" disabled={sending}>{sending ? 'Thinking…' : 'Send'}</button>
      </form>
    </div>
  )
}
