import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'

export function useAsync(asyncFn, deps = [], options = {}) {
  const { immediate = true } = options
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(immediate)
  const mountedRef = useRef(true)
  const requestIdRef = useRef(0)

  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
    }
  }, [])

  const fnRef = useRef(asyncFn)
  useLayoutEffect(() => { fnRef.current = asyncFn }, [asyncFn])

  const execute = useCallback(async (...args) => {
    const reqId = ++requestIdRef.current
    setLoading(true)
    setError(null)
    try {
      const result = await fnRef.current(...args)
      if (mountedRef.current && reqId === requestIdRef.current) {
        setData(result)
        setLoading(false)
      }
      return result
    } catch (err) {
      if (mountedRef.current && reqId === requestIdRef.current) {
        setError(err?.message || 'Something went wrong. Please retry.')
        setLoading(false)
      }
      return null
    }
  }, [])

  useEffect(() => {
    if (!immediate) return
    let cancelled = false
    queueMicrotask(() => {
      if (!cancelled) execute()
    })
    return () => {
      cancelled = true
      requestIdRef.current += 1
    }
    // The caller supplies the query inputs that trigger a fresh request.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [execute, immediate, ...deps])

  return { data, setData, error, loading, retry: execute }
}
