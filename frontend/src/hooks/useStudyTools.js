import { useEffect, useMemo, useState, useSyncExternalStore } from 'react'
import { useAuth } from '../context/useAuth'
import { useToast } from '../context/useToast'
import { safeGetStorage, safeRemoveStorage } from '../utils/format'
import { api } from '../services/api'
import { useAsync } from './useAsync'

function subscribe(notify) {
  window.addEventListener('storage', notify)
  window.addEventListener('study-change', notify)
  return () => {
    window.removeEventListener('storage', notify)
    window.removeEventListener('study-change', notify)
  }
}

function key(id, kind) {
  return 'recall-study:' + id + ':' + kind
}

export function clearStudyTools(id) {
  for (const kind of ['timer', 'reminders', 'settings']) safeRemoveStorage(key(id, kind))
  window.dispatchEvent(new Event('study-change'))
}

export function useStudyStore(kind) {
  const { student } = useAuth()
  const { pushToast } = useToast()
  const name = key(student.id, kind)
  const raw = useSyncExternalStore(subscribe, () => safeGetStorage(name))
  const data = useMemo(() => {
    try { return JSON.parse(raw) } catch { return null }
  }, [raw])
  function save(value) {
    try {
      if (value == null) localStorage.removeItem(name)
      else localStorage.setItem(name, JSON.stringify(value))
      window.dispatchEvent(new Event('study-change'))
      return true
    } catch {
      pushToast({ title: 'Unable to save. Check your browser storage.', variant: 'error' })
      return false
    }
  }
  return [data, save]
}

const defaults = { level: 'beginner', focus: 25, revision: 20, alerts: true }

export function useStudySettings() {
  const [settings, save] = useStudyStore('settings')
  return [{ ...defaults, ...settings }, save]
}

export function useClock(interval = 1000) {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const tick = () => setNow(Date.now())
    const id = setInterval(tick, interval)
    document.addEventListener('visibilitychange', tick)
    return () => {
      clearInterval(id)
      document.removeEventListener('visibilitychange', tick)
    }
  }, [interval])
  return now
}

export function useStudyTopics() {
  return useAsync(async () => (await api.getTopics()).topics, [])
}