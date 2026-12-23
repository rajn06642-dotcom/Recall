import { LayoutDashboard, Layers, BookOpen, History, Activity, CalendarClock, Sparkles, BarChart3, CircleHelp, Bell, Timer, Brain, Settings } from 'lucide-react'

export const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/workspace', label: 'Workspace', icon: Layers },
  { to: '/topics', label: 'Topics', icon: BookOpen },
  { to: '/history', label: 'Quiz History', icon: History },
  { to: '/learning-predictor', label: 'Learning Predictor', icon: Brain },
  { to: '/retention', label: 'Retention', icon: Activity },
  { to: '/planner', label: 'Revision Planner', icon: CalendarClock },
  { to: '/focus', label: 'Focus Timer', icon: Timer },
  { to: '/reminders', label: 'Reminders', icon: Bell },
  { to: '/tutor', label: 'AI Tutor', icon: Sparkles, accent: 'violet' },
  { to: '/performance', label: 'Performance', icon: BarChart3 },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/help', label: 'Help', icon: CircleHelp },
]
