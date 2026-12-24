import { lazy, Suspense, useLayoutEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AnimatePresence } from 'framer-motion'
import { useAuth } from './context/useAuth'
import { Sky } from './components/Sky'
import { AppShell } from './components/layout/AppShell'
import { RouteProgressBar } from './components/layout/RouteProgressBar'
import { PageSkeleton } from './components/ui/Skeleton'

// Public entry points should never show the dashboard skeleton.
import LandingPage from './pages/LandingPage'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'

const DashboardPage = lazy(() => import('./pages/DashboardPage'))
const TopicsPage = lazy(() => import('./pages/TopicsPage'))
const TopicDetailPage = lazy(() => import('./pages/TopicDetailPage'))
const QuizPage = lazy(() => import('./pages/QuizPage'))
const ResultsPage = lazy(() => import('./pages/ResultsPage'))
const RetentionPage = lazy(() => import('./pages/RetentionPage'))
const HistoryPage = lazy(() => import('./pages/HistoryPage'))
const FocusPage = lazy(() => import('./pages/FocusPage'))
const RemindersPage = lazy(() => import('./pages/RemindersPage'))
const LearningPredictorPage = lazy(() => import('./pages/LearningPredictorPage'))
const PlannerPage = lazy(() => import('./pages/PlannerPage'))
const TutorPage = lazy(() => import('./pages/TutorPage'))
const SettingsPage = lazy(() => import('./pages/SettingsPage'))
const HelpPage = lazy(() => import('./pages/HelpPage'))
const WorkspacePage = lazy(() => import('./pages/WorkspacePage'))
const PerformancePage = lazy(() => import('./pages/PerformancePage'))
const DemoControlsPage = lazy(() => import('./pages/DemoControlsPage'))
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'))

function HomeRoute() {
  const { isAuthenticated } = useAuth()
  if (!isAuthenticated) return <LandingPage />
  return (
    <AppShell>
      <DashboardPage />
    </AppShell>
  )
}

function ProtectedRoute({ children }) {
  const { isAuthenticated } = useAuth()
  if (!isAuthenticated) return <Navigate to="/login" replace />
  return <AppShell>{children}</AppShell>
}

function FocusProtectedRoute({ children }) {
  const { isAuthenticated } = useAuth()
  if (!isAuthenticated) return <Navigate to="/login" replace />
  return (
    <main className="study-shell relative min-h-screen px-4 sm:px-6 lg:px-8 py-6">
      <Sky ambient />
      {children}
    </main>
  )
}

function NotFoundRoute() {
  const { isAuthenticated } = useAuth()
  if (isAuthenticated) {
    return (
      <AppShell>
        <NotFoundPage />
      </AppShell>
    )
  }
  return <NotFoundPage />
}

function SuspenseFallback() {
  return (
    <>
      <RouteProgressBar active />
      <div className="p-6 max-w-[1280px] mx-auto">
        <PageSkeleton />
      </div>
    </>
  )
}

export default function App() {
  const location = useLocation()
  useLayoutEffect(() => {
    if (!location.hash) window.scrollTo(0, 0)
  }, [location.pathname, location.hash])

  return (
    <Suspense fallback={<SuspenseFallback />}>
      <AnimatePresence mode="wait">
        <Routes location={location} key={location.pathname}>
          <Route path="/welcome" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          <Route path="/" element={<HomeRoute />} />
          <Route
            path="/topics"
            element={
              <ProtectedRoute>
                <TopicsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/topics/:topicId"
            element={
              <ProtectedRoute>
                <TopicDetailPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/quiz/:topicId"
            element={
              <FocusProtectedRoute>
                <QuizPage />
              </FocusProtectedRoute>
            }
          />
          <Route
            path="/results/:attemptId"
            element={
              <ProtectedRoute>
                <ResultsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/history"
            element={
              <ProtectedRoute>
                <HistoryPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/retention"
            element={
              <ProtectedRoute>
                <RetentionPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/planner"
            element={
              <ProtectedRoute>
                <PlannerPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/tutor"
            element={
              <ProtectedRoute>
                <TutorPage />
              </ProtectedRoute>
            }
          />
          <Route path="/focus" element={<ProtectedRoute><FocusPage /></ProtectedRoute>} />
          <Route path="/reminders" element={<ProtectedRoute><RemindersPage /></ProtectedRoute>} />
          <Route path="/learning-predictor" element={<ProtectedRoute><LearningPredictorPage /></ProtectedRoute>} />
          <Route path="/settings" element={<ProtectedRoute><SettingsPage /></ProtectedRoute>} />
          <Route path="/evaluation" element={<Navigate to="/help" replace />} />
          <Route path="/privacy" element={<Navigate to="/help" replace />} />
          <Route
            path="/help"
            element={
              <ProtectedRoute>
                <HelpPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/workspace"
            element={
              <ProtectedRoute>
                <WorkspacePage />
              </ProtectedRoute>
            }
          />
          <Route path="/recommendations" element={<Navigate to="/planner?tips=1" replace />} />
          <Route
            path="/performance"
            element={
              <ProtectedRoute>
                <PerformancePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/demo"
            element={
              <ProtectedRoute>
                <DemoControlsPage />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<NotFoundRoute />} />
        </Routes>
      </AnimatePresence>
    </Suspense>
  )
}
