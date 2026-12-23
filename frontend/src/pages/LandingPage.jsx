import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, BrainCircuit, CalendarCheck2, ChartNoAxesCombined, Layers, ChevronDown, RotateCcw } from 'lucide-react'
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

const scenes = [
  ['01', 'The lesson', 'You learn it', 'today.', 'Meet Priya. She just learned how a stack works in programming. The last item added is the first one out, like plates on a shelf.'],
  ['02', 'The challenge', 'What stays', 'tomorrow?', 'Priya adds three plates to a stack. First blue, then white, then violet. Which plate comes off first?'],
  ['03', 'The review', 'Remember it', 'for longer.', 'Recall uses your quiz history to estimate when a topic might fade. A short review at the right time helps you keep it fresh.'],
]

function LearningStory() {
  const root = useRef(null)
  const progress = useRef(0)
  const [scene, setScene] = useState(0)
  const [answer, setAnswer] = useState('')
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
    if (index === 0) setAnswer('')
    const el = root.current
    const travel = el.offsetHeight - el.firstElementChild.offsetHeight
    window.scrollTo({ top: window.scrollY + el.getBoundingClientRect().top + travel*index/2,
      behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
  }
  const [number, title, line, highlight, text] = scenes[scene]

  return (
    <section className="story" ref={root} id="story" aria-label="Priya's learning story">
      <div className="story-screen" data-scene={scene}>
        <Sky />
        <div className="story-grid">
          <div className="story-copy">
            <div key={number} className="chapter">
              <p className="chapter-label"><span>{number}</span> {title}</p>
              <h1>{line}<br /><span>{highlight}</span></h1>
              <p className="abstract">{text}</p>
            </div>
            {scene === 1 && (
              <div className="story-quiz">
                {['Blue', 'White', 'Violet'].map(color => (
                  <button type="button" key={color} aria-pressed={answer === color} onClick={() => setAnswer(color)}>{color}</button>
                ))}
                <p role="status">{answer && (answer === 'Violet' ? 'Correct! Violet went on last, so it comes off first.' : 'Think of the plate on top. Try again.')}</p>
              </div>
            )}
            <div className="launch-actions">
              {scene === 2 ? <Link className="recall-primary" to="/register">Start learning <ArrowRight size={18} /></Link> :
                <button className="recall-primary" onClick={() => go(scene+1)}>{scene ? 'See the review' : 'Test your memory'} <ArrowRight size={18} /></button>}
              {scene ? <button className="story-link" onClick={() => go(0)}><RotateCcw size={16} /> Replay</button> :
                <Link to="/login">Sign in</Link>}
            </div>
          </div>
          <div className="story-actor">
            <Companion story={progress} />
            <div className="plate-stack" aria-hidden="true">
              <i /><i /><i className={answer === 'Violet' || scene === 2 ? 'popped' : ''} />
            </div>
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
          <a href="#top">Story</a>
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
