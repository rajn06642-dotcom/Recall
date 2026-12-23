import { LayoutDashboard, Layers, BookOpen, History, Activity, CalendarClock, Wand2, Sparkles, BarChart3, ShieldCheck, Shield } from 'lucide-react'

export const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/workspace', label: 'Workspace', icon: Layers },
  { to: '/topics', label: 'Topics', icon: BookOpen },
  { to: '/history', label: 'Quiz History', icon: History },
  { to: '/retention', label: 'Retention', icon: Activity },
  { to: '/planner', label: 'Planner', icon: CalendarClock },
  { to: '/recommendations', label: 'AI Plans', icon: Wand2, accent: 'violet' },
  { to: '/tutor', label: 'AI Tutor', icon: Sparkles, accent: 'violet' },
  { to: '/performance', label: 'Performance', icon: BarChart3 },
  { to: '/evaluation', label: 'Evaluation', icon: ShieldCheck },
  { to: '/privacy', label: 'Privacy', icon: Shield },
]
