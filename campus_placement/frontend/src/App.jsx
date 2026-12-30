import { useEffect, useRef, useState } from 'react'
import './App.css'

const SAMPLE_QUERIES = [
  'Which companies am I eligible for?',
  'Why am I not eligible for Wipro?',
  'What is the minimum CGPA for TCS?',
  'What is my application status?',
  'When is my next interview?',
  'How should I prepare for my interview?',
]

function App() {
  const [students, setStudents] = useState([])
  const [selectedStudentId, setSelectedStudentId] = useState('101')
  const [studentDetail, setStudentDetail] = useState(null)
  const [companies, setCompanies] = useState([])
  const [health, setHealth] = useState({ gemini_configured: false, model: 'gemini-3.5-flash-lite' })
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [messages, setMessages] = useState([
    {
      role: 'bot',
      text: 'Hi! Select a student profile or General Mode, then tap a quick question or type your own.',
      meta: 'Placement Assistant • Ready',
    },
  ])

  const chatEndRef = useRef(null)

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  useEffect(() => {
    fetch('/api/health')
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => {})

    fetch('/api/students')
      .then((r) => r.json())
      .then(setStudents)
      .catch(() => {})

    fetch('/api/companies')
      .then((r) => r.json())
      .then(setCompanies)
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (!selectedStudentId) {
      setStudentDetail(null)
      return
    }
    fetch(`/api/student/${selectedStudentId}`)
      .then((r) => (r.ok ? r.json() : null))
      .then(setStudentDetail)
      .catch(() => setStudentDetail(null))
  }, [selectedStudentId])

  const sendQuery = async (textToSend) => {
    const trimmed = (textToSend ?? query).trim()
    if (!trimmed || loading) return

    setQuery('')
    setMessages((prev) => [...prev, { role: 'user', text: trimmed }])
    setLoading(true)

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: trimmed,
          student_id: selectedStudentId ? Number(selectedStudentId) : null,
        }),
      })
      const data = await res.json()

      if (!res.ok) {
        setMessages((prev) => [
          ...prev,
          { role: 'bot', text: data.error || 'Request failed.', meta: 'Error' },
        ])
      } else {
        const modeLabel = data.mode === 'gemini' ? `Gemini (${data.model})` : 'Local Engine'
        const toolsLabel =
          data.tools_used && data.tools_used.length > 0
            ? data.tools_used.join(' → ')
            : data.tool_used
        const errorNote = data.error ? `\n\n[Gemini fallback note: ${data.error}]` : ''
        setMessages((prev) => [
          ...prev,
          {
            role: 'bot',
            text: `${data.answer}${errorNote}`,
            meta: `${modeLabel} • ${toolsLabel}`,
          },
        ])
      }
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: 'bot',
          text: 'Could not reach the Flask backend at /api/chat. Make sure `python app.py` is running on port 5000.',
          meta: 'Connection Error',
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  const isGeminiReady = health.gemini_configured
  const cgpaPercent = studentDetail
    ? Math.min(100, Math.max(0, (Number(studentDetail.student.cgpa) / 10) * 100))
    : 0

  return (
    <div className="app-shell">
      <div className="bg-aurora" aria-hidden="true">
        <div className="aurora-blob aurora-1" />
        <div className="aurora-blob aurora-2" />
        <div className="aurora-blob aurora-3" />
      </div>

      <header className="topbar">
        <div className="brand">
          <div className="brand-orb" aria-hidden="true">🎓</div>
          <div>
            <h1>Campus Placement Assistant</h1>
            <p className="subtitle">Smart Eligibility, Applications & Interview Prep</p>
          </div>
        </div>

        <div className="topbar-controls">
          <span className={`status-pill ${isGeminiReady ? 'active' : 'fallback'}`}>
            <span className="status-dot" />
            {isGeminiReady ? `Gemini Ready` : 'Local Mode'}
          </span>
          <select
            value={selectedStudentId}
            onChange={(e) => setSelectedStudentId(e.target.value)}
            aria-label="Select Student"
          >
            {students.map((s) => (
              <option key={s.student_id} value={String(s.student_id)}>
                {s.student_id} — {s.student_name} ({s.department})
              </option>
            ))}
            <option value="">General Mode</option>
          </select>
        </div>
      </header>

      <main className="workspace">
        <aside className="sidebar" key={selectedStudentId || 'general'}>
          {studentDetail ? (
            <>
              <section className="card">
                <h2>Student Profile</h2>
                <div className="stat-grid">
                  <div className="stat-tile">
                    <span className="label">Name</span>
                    <strong>{studentDetail.student.student_name}</strong>
                  </div>
                  <div className="stat-tile">
                    <span className="label">Department</span>
                    <strong>{studentDetail.student.department}</strong>
                  </div>
                  <div className="stat-tile">
                    <span className="label">CGPA</span>
                    <strong>{studentDetail.student.cgpa}</strong>
                  </div>
                  <div className="stat-tile">
                    <span className="label">Backlogs</span>
                    <strong>{studentDetail.student.backlogs}</strong>
                  </div>
                </div>
                <div className="cgpa-bar-wrap">
                  <div className="cgpa-bar-header">
                    <span>Academic Score</span>
                    <span>{studentDetail.student.cgpa} / 10.0</span>
                  </div>
                  <div className="cgpa-bar-track">
                    <div className="cgpa-bar-fill" style={{ width: `${cgpaPercent}%` }} />
                  </div>
                </div>
              </section>

              <section className="card">
                <h2>Eligibility</h2>
                <ul className="compact-list">
                  {studentDetail.eligibility.map((item, idx) => (
                    <li
                      key={item.company_name}
                      className={item.eligible ? 'ok' : 'no'}
                      style={{ animationDelay: `${idx * 45}ms` }}
                    >
                      <div>
                        <strong>{item.company_name}</strong>
                        <div className="muted">
                          {item.job_title} · {item.package_lpa} LPA
                        </div>
                      </div>
                      <span className="tag">{item.eligible ? 'Eligible' : 'Not Eligible'}</span>
                    </li>
                  ))}
                </ul>
              </section>

              <section className="card">
                <h2>Applications & Interviews</h2>
                {studentDetail.applications.length === 0 ? (
                  <p className="muted">No applications yet.</p>
                ) : (
                  <ul className="compact-list">
                    {studentDetail.applications.map((app, idx) => (
                      <li key={app.application_id} style={{ animationDelay: `${idx * 45}ms` }}>
                        <div>
                          <strong>{app.company_name}</strong>
                          <div className="muted">{app.job_title}</div>
                        </div>
                        <span className="tag neutral">{app.application_status}</span>
                      </li>
                    ))}
                  </ul>
                )}
                {studentDetail.interviews.length > 0 && (
                  <>
                    <h3>Interviews</h3>
                    <ul className="compact-list">
                      {studentDetail.interviews.map((iv, idx) => (
                        <li key={iv.interview_id} style={{ animationDelay: `${idx * 45}ms` }}>
                          <div>
                            <strong>{iv.company_name}</strong>
                            <div className="muted">{iv.interview_round}</div>
                          </div>
                          <span className="muted">{iv.interview_date}</span>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </section>
            </>
          ) : (
            <section className="card">
              <h2>Companies & Roles</h2>
              <ul className="compact-list">
                {companies.map((c, idx) => (
                  <li key={c.company_id} style={{ animationDelay: `${idx * 45}ms` }}>
                    <div>
                      <strong>{c.company_name}</strong> ({c.location})
                      <div className="muted">{c.job_title}</div>
                    </div>
                    <span className="tag neutral">{c.package_lpa} LPA</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </aside>

        <section className="chat-panel">
          <div className="chips">
            {SAMPLE_QUERIES.map((q) => (
              <button
                key={q}
                type="button"
                className="chip"
                onClick={() => sendQuery(q)}
                disabled={loading}
              >
                {q}
              </button>
            ))}
          </div>

          <div className="chat-box">
            {messages.map((m, idx) => (
              <div key={idx} className={`msg ${m.role}`}>
                {m.meta && <div className="meta">{m.meta}</div>}
                <div>{m.text}</div>
              </div>
            ))}
            {loading && (
              <div className="msg bot typing-bubble" aria-label="Thinking">
                <span className="typing-dot" />
                <span className="typing-dot" />
                <span className="typing-dot" />
              </div>
            )}
            <div ref={chatEndRef} />
          </div>

          <form
            className="input-row"
            onSubmit={(e) => {
              e.preventDefault()
              sendQuery()
            }}
          >
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask anything about eligibility, cutoffs, applications, or prep..."
            />
            <button type="submit" className="primary-btn" disabled={loading || !query.trim()}>
              Send
            </button>
          </form>
        </section>
      </main>
    </div>
  )
}

export default App
