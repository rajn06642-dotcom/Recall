import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowDownRight,
  ArrowRight,
  BookOpen,
  Brain,
  CalendarDays,
  MoveUpRight,
  Sparkles,
  Target,
} from 'lucide-react'

export function RecallBrand({ to = '#top' }) {
  if (to.startsWith('#')) {
    return (
      <a href={to} className="brand auth-brand">
        <span className="brand-icon">
          <Brain size={19} />
        </span>
        <span>
          recall<span className="brand-dot">.</span>
          <small>STUDY NOTES &amp; REVISION</small>
        </span>
      </a>
    )
  }

  return (
    <Link to={to} className="brand auth-brand">
      <span className="brand-icon">
        <Brain size={19} />
      </span>
      <span>
        recall<span className="brand-dot">.</span>
        <small>STUDY NOTES &amp; REVISION</small>
      </span>
    </Link>
  )
}

export default function LandingPage() {
  const navigate = useNavigate()

  return (
    <div className="landing" id="top">
      <header className="landing-nav">
        <RecallBrand to="#top" />
        <nav>
          <a href="#approach">Our approach</a>
          <a href="#why">Why Recall</a>
        </nav>
        <div>
          <button type="button" className="nav-login" onClick={() => navigate('/login')}>
            Sign in
          </button>
          <button
            type="button"
            className="recall-primary landing-cta"
            onClick={() => navigate('/register')}
          >
            Start your notebook <ArrowRight size={15} />
          </button>
        </div>
      </header>

      <main>
        <section className="landing-hero">
          <div className="hero-copy">
            <div className="eyebrow">
              <span className="live-dot" /> LEARNING, WITH A LONGER MEMORY
            </div>
            <h1>
              Make room for what you <em>learn.</em>
            </h1>
            <p className="hero-lede">
              Good ideas deserve more than one visit. Recall helps you see what’s fading,
              return at the right time, and find out what stayed.
            </p>
            <div className="hero-actions">
              <button
                type="button"
                className="recall-primary"
                onClick={() => navigate('/register')}
              >
                Start learning with Recall <ArrowRight size={16} />
              </button>
              <a href="#approach">
                Take a look around <ArrowDownRight size={15} />
              </a>
            </div>
            <div className="hero-footnote">
              <span>01</span> A quieter way to keep learning moving.
            </div>
          </div>

          <div className="forecast-wrap">
            <div className="forecast-pin">
              YOUR STUDY FORECAST <MoveUpRight size={13} />
            </div>
            <article className="forecast-card">
              <div className="forecast-top">
                <div>
                  <span className="forecast-kicker">A NOTE FROM YOUR MEMORY</span>
                  <h2>Some things need a second visit.</h2>
                </div>
                <span className="forecast-stamp">
                  <CalendarDays size={16} />
                </span>
              </div>

              <div className="memory-chart">
                <div className="chart-y">
                  <span>FRESH</span>
                  <span>FADING</span>
                </div>
                <svg
                  viewBox="0 0 420 156"
                  role="img"
                  aria-label="Illustration of recall fading over time and improving after a review"
                >
                  <path className="chart-grid" d="M20 22H408M20 72H408M20 122H408" />
                  <path className="chart-dash" d="M20 72H408" />
                  <path
                    className="chart-fade"
                    d="M20 27 C75 36 97 77 144 94 S223 124 275 133 S349 143 408 147"
                  />
                  <path
                    className="chart-review"
                    d="M20 27 C75 36 97 77 144 94 C164 103 165 61 178 48 C199 39 219 77 246 90 C265 100 266 63 280 51 C305 42 328 83 351 96 S386 111 408 117"
                  />
                  <circle cx="164" cy="73" r="4" />
                  <circle cx="266" cy="62" r="4" />
                  <text x="146" y="57">REVISIT</text>
                  <text x="249" y="40">REVISIT</text>
                </svg>
                <div className="chart-x">
                  <span>STUDY</span>
                  <span>A FEW DAYS</span>
                  <span>A LITTLE LATER</span>
                </div>
              </div>

              <div className="forecast-bottom">
                <span>
                  <i className="legend-recall" /> Recall with a review
                </span>
                <span>
                  <i className="legend-fade" /> Without a review
                </span>
              </div>

              <div className="forecast-note">
                <Sparkles size={14} />
                <span>
                  A short session at the right moment can make it easier to find that knowledge
                  again.
                </span>
              </div>
            </article>
            <div className="forecast-index">
              FIELD NOTE No. 01 <span>·</span> THE FORGETTING CURVE
            </div>
          </div>
        </section>

        <section className="landing-principle" id="why">
          <span>LEARNING DOESN’T HAPPEN ALL AT ONCE</span>
          <p>
            Forgetting is part of learning. The useful question is <em>when to come back.</em>
          </p>
          <a href="#approach">
            See how Recall helps <ArrowRight size={14} />
          </a>
        </section>

        <section className="approach" id="approach">
          <div className="approach-heading">
            <span className="section-kicker">A SIMPLE ROUTINE</span>
            <h2>Learn it. Leave it. Find it again.</h2>
            <p>One small loop that makes studying feel more intentional.</p>
          </div>
          <div className="approach-steps">
            <article>
              <span className="step-num">01</span>
              <BookOpen size={19} />
              <h3>Keep a record</h3>
              <p>Add a topic, how hard it feels, and when you last studied it.</p>
            </article>
            <article>
              <span className="step-num">02</span>
              <Target size={19} />
              <h3>Check what stayed</h3>
              <p>Use a short quiz to practise remembering, then log the result.</p>
            </article>
            <article>
              <span className="step-num">03</span>
              <CalendarDays size={19} />
              <h3>Come back in time</h3>
              <p>See what is due and get a manageable plan for your next session.</p>
            </article>
          </div>
        </section>

        <section className="landing-end">
          <div>
            <span className="section-kicker">A NOTEBOOK THAT MEETS YOU WHERE YOU ARE</span>
            <h2>Start with one thing you’re learning.</h2>
          </div>
          <button
            type="button"
            className="recall-primary"
            onClick={() => navigate('/register')}
          >
            Make your account <ArrowRight size={15} />
          </button>
        </section>
      </main>

      <footer className="landing-footer">
        <RecallBrand to="#top" />
        <span>Built for the long game of learning.</span>
        <button type="button" onClick={() => navigate('/login')}>
          Already have an account? Sign in <ArrowRight size={13} />
        </button>
      </footer>
    </div>
  )
}
