import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { APP_THEMES, DEFAULT_APP_THEME } from '../features/chess/appThemes'
import { BOARD_THEMES, DEFAULT_BOARD_THEME } from '../features/chess/boardThemes'
import {
  DEFAULT_SEASON_MODE,
  fetchLocalSeasonFromWeather,
  resolveActiveSeason,
  SEASON_MODES,
} from '../features/chess/seasonalThemes'

const BOARD_THEME_STORAGE_KEY = 'chess_board_theme'
const APP_THEME_STORAGE_KEY = 'chess_app_theme'
const SEASON_MODE_STORAGE_KEY = 'chess_season_mode'
const WEATHER_OVERRIDE_STORAGE_KEY = 'chess_weather_override'
const WEATHER_TEMP_STORAGE_KEY = 'chess_weather_temp'

const ThemeContext = createContext(null)

function readStoredKey(storageKey, validMap, fallbackKey) {
  try {
    const stored = window.localStorage.getItem(storageKey)
    if (stored && validMap[stored]) {
      return stored
    }
  } catch {
    return fallbackKey
  }
  return fallbackKey
}

function readStoredString(storageKey) {
  try {
    return window.localStorage.getItem(storageKey) || ''
  } catch {
    return ''
  }
}

export function ThemeProvider({ children }) {
  const [boardTheme, setBoardThemeState] = useState(() =>
    readStoredKey(BOARD_THEME_STORAGE_KEY, BOARD_THEMES, DEFAULT_BOARD_THEME)
  )
  const [appTheme, setAppThemeState] = useState(() =>
    readStoredKey(APP_THEME_STORAGE_KEY, APP_THEMES, DEFAULT_APP_THEME)
  )
  const [seasonMode, setSeasonModeState] = useState(() =>
    readStoredKey(SEASON_MODE_STORAGE_KEY, SEASON_MODES, DEFAULT_SEASON_MODE)
  )
  const [weatherOverride, setWeatherOverride] = useState(() => {
    const saved = readStoredString(WEATHER_OVERRIDE_STORAGE_KEY)
    return saved && SEASON_MODES[saved] && saved !== 'auto' ? saved : null
  })
  const [weatherTempC, setWeatherTempC] = useState(() => {
    const saved = readStoredString(WEATHER_TEMP_STORAGE_KEY)
    if (!saved) {
      return null
    }
    const parsed = Number(saved)
    return Number.isFinite(parsed) ? parsed : null
  })
  const [weatherLoading, setWeatherLoading] = useState(false)
  const [weatherError, setWeatherError] = useState('')

  const activeSeason = useMemo(
    () => resolveActiveSeason(seasonMode, weatherOverride),
    [seasonMode, weatherOverride]
  )

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', appTheme)
    try {
      window.localStorage.setItem(APP_THEME_STORAGE_KEY, appTheme)
    } catch {
      return
    }
  }, [appTheme])

  useEffect(() => {
    try {
      window.localStorage.setItem(BOARD_THEME_STORAGE_KEY, boardTheme)
    } catch {
      return
    }
  }, [boardTheme])

  useEffect(() => {
    document.documentElement.setAttribute('data-season', activeSeason)
    try {
      window.localStorage.setItem(SEASON_MODE_STORAGE_KEY, seasonMode)
    } catch {
      return
    }
  }, [seasonMode, activeSeason])

  const syncLocalWeather = useCallback(async () => {
    setWeatherLoading(true)
    setWeatherError('')
    try {
      const { season, temperature } = await fetchLocalSeasonFromWeather()
      setWeatherOverride(season)
      setWeatherTempC(temperature)
      setSeasonModeState('auto')
      try {
        window.localStorage.setItem(WEATHER_OVERRIDE_STORAGE_KEY, season)
        if (temperature !== null) {
          window.localStorage.setItem(WEATHER_TEMP_STORAGE_KEY, String(temperature))
        }
      } catch {
        return
      }
    } catch (error) {
      setWeatherError(error.message || 'Unable to detect local weather.')
    } finally {
      setWeatherLoading(false)
    }
  }, [])

  const value = useMemo(() => {
    const setBoardTheme = (nextTheme) => {
      if (BOARD_THEMES[nextTheme]) {
        setBoardThemeState(nextTheme)
      }
    }
    const setAppTheme = (nextTheme) => {
      if (APP_THEMES[nextTheme]) {
        setAppThemeState(nextTheme)
      }
    }
    const setSeasonMode = (nextMode) => {
      if (SEASON_MODES[nextMode]) {
        setSeasonModeState(nextMode)
        if (nextMode !== 'auto') {
          setWeatherOverride(null)
          setWeatherTempC(null)
          try {
            window.localStorage.removeItem(WEATHER_OVERRIDE_STORAGE_KEY)
            window.localStorage.removeItem(WEATHER_TEMP_STORAGE_KEY)
          } catch {
            return
          }
        }
      }
    }
    return {
      boardTheme,
      setBoardTheme,
      appTheme,
      setAppTheme,
      seasonMode,
      setSeasonMode,
      activeSeason,
      weatherTempC,
      weatherLoading,
      weatherError,
      syncLocalWeather,
      activeBoardThemeConfig: BOARD_THEMES[boardTheme] || BOARD_THEMES[DEFAULT_BOARD_THEME],
      activeAppThemeConfig: APP_THEMES[appTheme] || APP_THEMES[DEFAULT_APP_THEME],
      activeSeasonConfig: SEASON_MODES[activeSeason] || SEASON_MODES.off,
    }
  }, [boardTheme, appTheme, seasonMode, activeSeason, weatherTempC, weatherLoading, weatherError, syncLocalWeather])

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export function useTheme() {
  const context = useContext(ThemeContext)
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider.')
  }
  return context
}
