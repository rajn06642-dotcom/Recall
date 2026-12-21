import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowLeft, Compass } from 'lucide-react'
import { scaleIn } from '../motion/variants'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageTransition } from '../components/ui/PageTransition'

export default function NotFoundPage() {
  const navigate = useNavigate()

  return (
    <PageTransition className="min-h-[70vh] flex items-center justify-center p-4">
      <motion.div variants={scaleIn} initial="hidden" animate="visible" className="w-full max-w-md">
        <Card className="rounded-3xl p-8 text-center space-y-5">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[var(--accent-cyan-soft)] text-[var(--accent-cyan)] border border-[var(--accent-cyan)]/30">
            <Compass className="h-7 w-7" aria-hidden="true" />
          </div>
          <div>
            <p className="text-4xl font-bold tabular-nums text-[var(--text)]">404</p>
            <h1 className="mt-2 text-lg font-semibold text-[var(--text)]">Page not found</h1>
            <p className="mt-1 text-sm text-[var(--text-muted)]">
              That route does not exist in Recall. Head back to your dashboard to keep studying.
            </p>
          </div>
          <Button onClick={() => navigate('/')} className="mx-auto">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to dashboard
          </Button>
        </Card>
      </motion.div>
    </PageTransition>
  )
}
