import { useLocation } from 'react-router-dom'

export function useStudyDestination() {
  const { state } = useLocation()
  const route = state?.destination
  return ['/tutor', '/topics', '/planner'].includes(route) ? route : '/'
}
