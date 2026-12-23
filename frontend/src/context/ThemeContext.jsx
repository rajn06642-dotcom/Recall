import { useCallback, useEffect, useMemo, useState } from 'react'
import { safeGetStorage, safeSetStorage } from '../utils/format'

import { ThemeContext } from './useTheme'

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(() => {
    const saved = safeGetStorage('recall-theme', 'light')
    return saved === 'light' || saved === 'dark' ? saved : 'light'
  })

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    safeSetStorage('recall-theme', theme)
  }, [theme])

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'))
  }, [])

  const value = useMemo(() => ({ theme, setTheme, toggleTheme }), [theme, toggleTheme])
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}
