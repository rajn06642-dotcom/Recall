import { httpRequest } from './http'
import { mockAnalyzeSyllabus } from './mockExtras'
import {
  mockAdvanceDemoDays,
  mockCompleteChallenge,
  mockCompletePlanItem,
  mockDeletePrivacyData,
  mockExplainWithTutor,
  mockExportPrivacyData,
  mockGenerateQuiz,
  mockGetAttempt,
  mockGetDashboard,
  mockGetDemoStatus,
  mockGetEvaluationModel,
  mockGetEvaluationSystem,
  mockGetPlan,
  mockGetPrediction,
  mockGetQuiz,
  mockGetRecommendation,
  mockGetSessions,
  mockGetSubjects,
  mockGetTopicDetail,
  mockGetTopics,
  mockListRecommendations,
  mockLogin,
  mockLogSession,
  mockRegister,
  mockSeedDemoStudent,
  mockSubmitFeedback,
  mockSubmitQuiz,
} from './mockApi'

/**
 * Mode:
 * - VITE_USE_MOCKS=true   -> all mock fixtures
 * - VITE_USE_MOCKS=hybrid -> real Phase 1 API + mocks ONLY for unimplemented endpoints in MOCK_FALLBACK
 * - VITE_USE_MOCKS=false  -> all real API (default in production builds)
 */
const DEFAULT_MODE = import.meta.env.PROD ? 'false' : 'hybrid'
export const API_MODE = String(import.meta.env.VITE_USE_MOCKS ?? DEFAULT_MODE).toLowerCase()
export const USE_MOCKS = API_MODE === 'true'
export const IS_HYBRID = API_MODE === 'hybrid'

// Endpoints NOT yet implemented on the FastAPI backend (used only in hybrid mode)
export const MOCK_FALLBACK = new Set([
  'advanceDemoDays',
  'getDemoStatus',
  'seedDemoStudent',
])

const shouldMock = (name) => USE_MOCKS || (IS_HYBRID && MOCK_FALLBACK.has(name))

export const api = {
  mode: API_MODE,
  isMockMode: USE_MOCKS,
  isHybridMode: IS_HYBRID,
  isMockedEndpoint: shouldMock,

  getSubjects() {
    return shouldMock('getSubjects') ? mockGetSubjects() : httpRequest('/subjects')
  },

  getTopics() {
    return shouldMock('getTopics') ? mockGetTopics() : httpRequest('/topics')
  },

  getTopicDetail(topicId) {
    return shouldMock('getTopicDetail')
      ? mockGetTopicDetail(topicId)
      : httpRequest(`/topics/${encodeURIComponent(topicId)}`)
  },

  getQuiz(topicId, options = {}) {
    const { level = 'beginner', count, source = 'ai', placement = false } = typeof options === 'number' ? { count: options } : options
    if (shouldMock('getQuiz')) return mockGetQuiz(topicId, { level, count, source })
    const params = new URLSearchParams({ level, source })
    if (count) params.set('count', String(count))
    if (placement) params.set('placement', '1')
    return httpRequest(`/quiz/${encodeURIComponent(topicId)}?${params.toString()}`, {
      timeoutMs: 90000,
    })
  },

  submitQuiz(payload) {
    return shouldMock('submitQuiz')
      ? mockSubmitQuiz(payload)
      : httpRequest('/quiz/submit', { method: 'POST', body: payload })
  },

  getAttempt(attemptId) {
    return shouldMock('getAttempt')
      ? mockGetAttempt(attemptId)
      : httpRequest(`/attempts/${encodeURIComponent(attemptId)}`)
  },

  getAttemptHistory(studentId) {
    return shouldMock('getAttempt')
      ? Promise.resolve({ attempts: [] })
      : httpRequest(`/attempts/student/${encodeURIComponent(studentId)}`)
  },

  getDashboard(studentId) {
    return shouldMock('getDashboard')
      ? mockGetDashboard(studentId)
      : httpRequest(`/dashboard/${encodeURIComponent(studentId)}`)
  },

  getProfile(studentId) {
    return shouldMock('getDashboard')
      ? Promise.resolve(null)
      : httpRequest(`/profile/${encodeURIComponent(studentId)}`)
  },

  getTopicProfile(studentId, topicId, level = 'beginner') {
    return shouldMock('getPrediction')
      ? Promise.resolve(null)
      : httpRequest(
          `/profile/${encodeURIComponent(studentId)}/topics/${encodeURIComponent(topicId)}?level=${encodeURIComponent(level)}`
        )
  },

  getPrediction(studentId, topicId, level = 'beginner') {
    return shouldMock('getPrediction')
      ? mockGetPrediction(studentId, topicId, level)
      : httpRequest(
          `/predictions/${encodeURIComponent(studentId)}/${encodeURIComponent(topicId)}?level=${encodeURIComponent(level)}`
        )
  },

  getPlan(studentId) {
    return shouldMock('getPlan')
      ? mockGetPlan(studentId)
      : httpRequest(`/plan/${encodeURIComponent(studentId)}`)
  },

  completePlanItem(itemId) {
    return shouldMock('completePlanItem')
      ? mockCompletePlanItem(itemId)
      : httpRequest(`/plan/${encodeURIComponent(itemId)}/complete`, { method: 'POST' })
  },

  completeChallenge(challengeId, topicId, completed = true) {
    return shouldMock('completeChallenge')
      ? mockCompleteChallenge(challengeId, topicId, completed)
      : httpRequest(`/challenges/${encodeURIComponent(challengeId)}/complete`, {
          method: 'POST',
          body: { topic_id: topicId, completed },
        })
  },

  explainWithTutor(payload) {
    return shouldMock('explainWithTutor')
      ? mockExplainWithTutor(payload)
      : httpRequest('/llm/explain', { method: 'POST', body: payload, timeoutMs: 60000 })
  },

  generateQuiz(payload) {
    return shouldMock('generateQuiz')
      ? mockGenerateQuiz(payload)
      : httpRequest('/llm/generate-quiz', { method: 'POST', body: payload, timeoutMs: 60000 })
  },

  login(credentials) {
    return shouldMock('login')
      ? mockLogin(credentials)
      : httpRequest('/auth/login', { method: 'POST', body: credentials })
  },

  register(payload) {
    return shouldMock('register')
      ? mockRegister(payload)
      : httpRequest('/auth/register', { method: 'POST', body: payload })
  },

  googleLogin(credential) {
    return httpRequest('/auth/google', { method: 'POST', body: { credential } })
  },

  logSession(payload) {
    return shouldMock('logSession')
      ? mockLogSession(payload)
      : httpRequest('/learning-sessions', { method: 'POST', body: payload })
  },

  getSessions(studentId) {
    return shouldMock('getSessions')
      ? mockGetSessions(studentId)
      : httpRequest(`/learning-sessions/${encodeURIComponent(studentId)}`)
  },

  getRecommendation(payload) {
    return shouldMock('getRecommendation')
      ? mockGetRecommendation(payload)
      : httpRequest('/ai/recommend', { method: 'POST', body: payload, timeoutMs: 45000 })
  },

  analyzeSyllabus(payload) {
    return shouldMock('analyzeSyllabus')
      ? mockAnalyzeSyllabus(payload)
      : httpRequest('/ai/analyze-syllabus', { method: 'POST', body: payload, timeoutMs: 45000 })
  },

  getEvaluationModel() {
    return shouldMock('getEvaluationModel') ? mockGetEvaluationModel() : httpRequest('/evaluation/model')
  },

  getEvaluationSystem() {
    return shouldMock('getEvaluationSystem') ? mockGetEvaluationSystem() : httpRequest('/evaluation/system')
  },

  submitFeedback(payload) {
    return shouldMock('submitFeedback')
      ? mockSubmitFeedback(payload)
      : httpRequest('/feedback', { method: 'POST', body: payload })
  },

  exportData() {
    return shouldMock('exportData') ? mockExportPrivacyData() : httpRequest('/privacy/export')
  },

  deleteData() {
    return shouldMock('deleteData') ? mockDeletePrivacyData() : httpRequest('/privacy/delete', { method: 'DELETE' })
  },

  advanceDemoDays(days) {
    return shouldMock('advanceDemoDays')
      ? mockAdvanceDemoDays(days)
      : httpRequest('/demo/advance-days', { method: 'POST', body: { days } })
  },

  getDemoStatus() {
    return shouldMock('getDemoStatus') ? mockGetDemoStatus() : httpRequest('/demo/status')
  },

  seedDemoStudent() {
    return shouldMock('seedDemoStudent') ? mockSeedDemoStudent() : httpRequest('/demo/seed-student', { method: 'POST' })
  },

  regeneratePlan(studentId, options = {}) {
    return shouldMock('regeneratePlan')
      ? mockGetPlan(studentId)
      : httpRequest(`/plan/${encodeURIComponent(studentId)}/regenerate`, {
          method: 'POST',
          body: options,
        })
  },

  listRecommendations(studentId) {
    return shouldMock('listRecommendations')
      ? mockListRecommendations(studentId)
      : httpRequest(`/ai/recommendations/${encodeURIComponent(studentId)}`)
  },

  chatTutor(payload) {
    return shouldMock('chatTutor')
      ? mockExplainWithTutor({ ...payload, question: payload.message })
      : httpRequest('/ai/chat', { method: 'POST', body: payload, timeoutMs: 60000 })
  },
}
