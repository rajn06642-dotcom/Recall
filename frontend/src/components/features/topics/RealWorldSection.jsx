import { useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { fadeUp, stagger } from '../../../motion/variants'
import { Tabs } from '../../ui/Tabs'
import { RealWorldCard } from './RealWorldCard'

export function RealWorldSection({ items = [] }) {
  const [industry, setIndustry] = useState('All')

  const industries = useMemo(() => {
    const uniq = Array.from(new Set(items.map((i) => i.industry)))
    return [{ id: 'All', label: 'All industries' }, ...uniq.map((name) => ({ id: name, label: name }))]
  }, [items])

  const filtered = useMemo(
    () => (industry === 'All' ? items : items.filter((i) => i.industry === industry)),
    [items, industry]
  )

  if (!items.length) return null

  return (
    <section aria-labelledby="real-world-heading" className="space-y-4">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-3">
        <div>
          <h2 id="real-world-heading" className="text-lg font-semibold text-[var(--text)]">
            Real-World Applications
          </h2>
          <p className="text-xs text-[var(--text-muted)]">
            Where this concept shows up in everyday engineering and data roles.
          </p>
        </div>
        <div className="overflow-x-auto pb-1">
          <Tabs
            items={industries}
            activeId={industry}
            onChange={setIndustry}
            layoutId="real-world-industry-pill"
            size="sm"
          />
        </div>
      </div>

      {/* Horizontal snap carousel on mobile, 3-col grid on desktop */}
      <motion.div
        key={industry}
        variants={stagger}
        initial="hidden"
        animate="visible"
        className="flex md:grid md:grid-cols-2 lg:grid-cols-3 gap-4 overflow-x-auto md:overflow-visible snap-carousel px-0.5 pb-2 md:pb-0"
      >
        {filtered.map((item) => (
          <motion.div
            key={`${item.industry}-${item.scenario_title}`}
            variants={fadeUp}
            className="w-[86%] max-w-[320px] sm:w-[320px] md:w-auto md:max-w-none shrink-0 min-w-0"
          >
            <RealWorldCard item={item} />
          </motion.div>
        ))}
      </motion.div>
    </section>
  )
}
