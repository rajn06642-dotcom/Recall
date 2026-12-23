import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, BrainCircuit, CalendarCheck2, ChartNoAxesCombined, Layers, ChevronDown, RotateCcw, Sparkles } from 'lucide-react'
import { Sky } from '../components/Sky'
import { Companion } from '../components/Companion'

export function RecallBrand({ to = '/' }) {
  return (
    <Link to={to} className="brand auth-brand">
      <span className="brand-icon"><Layers size={24} aria-hidden="true" /></span>
      <span>Recall</span>
    </Link>
  )
}

const steps = [
  [BrainCircuit, 'Adaptive quizzes', 'Practise with questions that match your level and get instant feedback.'],
  [ChartNoAxesCombined, 'Memory tracking', 'See which topics are sticking and where a quick refresher could help.'],
  [CalendarCheck2, 'Smart scheduling', 'Get a personal review plan that changes with every study session.'],
]

const paths = [
  { label: 'Explain a topic', route: '/tutor', reply: 'Tell me what feels confusing. I can break it down and work through an example with you.', action: 'Ask Flora' },
  { label: 'Quiz me', route: '/topics', reply: 'Choose a topic and difficulty. After the quiz, we can look at the questions you missed.', action: 'Choose a topic' },
  { label: 'Plan my revision', route: '/planner', reply: 'Your planner uses your study history to suggest what to review next and when.', action: 'Open planner' },
]

const scenes = [
  ['01', 'Welcome', 'Hi, I\u2019m Flora.', 'Let\u2019s learn.', 'I\u2019m your AI study assistant at Recall. I can explain a tricky concept, quiz you, or help you decide what to review next.'],
  ['02', 'Your goal', 'How can', 'I help?', 'Choose what you need from this study session.'],
  ['03', 'Next step', 'Ready when', 'you are.', 'Sign in to pick up where you left off, or create an account to start your first study session.'],
]

function LearningStory() {
  const root = useRef(null)
  const progress = useRef(0)
  const [scene, setScene] = useState(0)
  const [choice, setChoice] = useState(null)
  useEffect(() => {
    const el = root.current
    function update() {
      const travel = el.offsetHeight - el.firstElementChild.offsetHeight
      progress.current = Math.max(0, Math.min(2, -2 * el.getBoundingClientRect().top / Math.max(1, travel)))
      setScene(Math.round(progress.current))
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    return () => {
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
    }
  }, [])
  const go = index => {
    if (index === 0) setChoice(null)
    const el = root.current
    const travel = el.offsetHeight - el.firstElementChild.offsetHeight
    window.scrollTo({ top: window.scrollY + el.getBoundingClientRect().top + travel*index/2,
      behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
  }
  const [number, title, line, highlight, text] = scenes[scene]

  return (
    <section className="story" ref={root} id="story" aria-label="Meet Flora, your study assistant">
      <div className="story-screen" data-scene={scene}>
        <Sky />
        <div className="story-grid">
          <div className="story-copy">
            <div key={number} className="chapter">
              <p className="chapter-label"><span>{number}</span> {title}</p>
              <h1>{line}<br /><span>{highlight}</span></h1>
              <p className="abstract">{scene === 2 && choice ? choice.reply : text}</p>
            </div>
            {scene === 1 && (
              <div className="study-choices">
                {paths.map(path => (
                  <button type="button" key={path.route} aria-pressed={choice === path} onClick={() => setChoice(path)}>{path.label}</button>
                ))}
                <p role="status">{choice?.reply}</p>
              </div>
            )}
            <div className="launch-actions">
              {scene === 2 ? (
                <Link className="recall-primary" to="/login" state={{ destination: choice?.route }}>
                  {choice?.action || 'Sign in'} <ArrowRight size={18} />
                </Link>
              ) : (
                <button className="recall-primary" onClick={() => go(scene+1)}>
                  {scene ? 'Continue' : 'Meet your assistant'} <ArrowRight size={18} />
                </button>
              )}
              {scene ? <button className="story-link" onClick={() => go(0)}><RotateCcw size={16} /> Start over</button> :
                <Link to="/login">Sign in</Link>}
            </div>
          </div>
          <div className="story-actor">
            <Companion story={progress} />
            <div className="assistant-id"><Sparkles size={16} /><strong>Flora</strong> AI study assistant</div>
          </div>
        </div>
        <div className="chapters">
          {scenes.map(([id, label], index) => (
            <button key={id} onClick={() => go(index)} aria-current={scene === index ? 'step' : undefined}>
              {id} <span>{label}</span>
            </button>
          ))}
          <a href="#features"><ChevronDown size={18} /> Features</a>
        </div>
      </div>
    </section>
  )
}

export default function LandingPage() {
  const [days, setDays] = useState(4)
  const recall = Math.round(100 * Math.exp(-days / 6))
  return (
    <div className="launch" data-theme="dark" id="top">
      <header className="launch-nav">
        <RecallBrand />
        <nav aria-label="Explore Recall">
          <a href="#top">Meet Flora</a>
          <a href="#features">Features</a>
          <a href="#memory">Memory lab</a>
        </nav>
        <div>
          <Link to="/login">Sign in</Link>
          <Link className="recall-primary" to="/register">Get started <ArrowRight size={16} /></Link>
        </div>
      </header>
      <main>
        <LearningStory />
        <section id="features" aria-label="Features" className="feature-grid">
          {steps.map(([Icon, title, description]) => (
            <article key={title}>
              <div><Icon size={24} strokeWidth={1.8} aria-hidden="true" /></div>
              <h2>{title}</h2><p>{description}</p>
            </article>
          ))}
        </section>
        <section id="memory" className="memory-lab">
          <div>
            <p className="signal">Memory lab</p>
            <h2>When should you revisit a lesson?</h2>
            <p>Move the slider to see how memory can fade after a lesson. This example uses a six-day memory stability. Your own forecast adapts to your study history.</p>
            <Link to="/register">Build my study plan <ArrowRight size={16} /></Link>
          </div>
          <div className="experiment" style={{ "--score": recall + "%" }}>
            <label htmlFor="days">Days since studying <strong>{days}</strong></label>
            <input id="days" type="range" min="0" max="14" value={days} onChange={e => setDays(Number(e.target.value))} />
            <output htmlFor="days"><b>{recall}%</b> estimated recall</output>
          </div>
        </section>
      </main>
      <footer><RecallBrand /><a href="/character-notices.md">3D credits</a><a href="#top">Back to top &uarr;</a></footer>
    </div>
  )
}
