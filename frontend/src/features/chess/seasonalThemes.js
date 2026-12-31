export const SEASON_MODES = {
  auto: { label: 'Auto (Season)', icon: '🌍' },
  winter: { label: 'Winter Snow', icon: '❄️' },
  spring: { label: 'Spring Petals', icon: '🌸' },
  summer: { label: 'Summer Sun', icon: '☀️' },
  fall: { label: 'Fall Leaves', icon: '🍂' },
  rain: { label: 'Rainy Day', icon: '🌧️' },
  off: { label: 'Off', icon: '⊘' },
}

export const DEFAULT_SEASON_MODE = 'auto'

export function detectSeasonByDate(date = new Date()) {
  const month = date.getMonth()
  if (month === 11 || month === 0 || month === 1) {
    return 'winter'
  }
  if (month >= 2 && month <= 4) {
    return 'spring'
  }
  if (month >= 5 && month <= 7) {
    return 'summer'
  }
  return 'fall'
}

export function mapWeatherCodeToSeason(weatherCode, fallbackDate = new Date()) {
  if (typeof weatherCode !== 'number') {
    return detectSeasonByDate(fallbackDate)
  }
  if ((weatherCode >= 71 && weatherCode <= 77) || weatherCode === 85 || weatherCode === 86) {
    return 'winter'
  }
  if (
    (weatherCode >= 51 && weatherCode <= 67) ||
    (weatherCode >= 80 && weatherCode <= 82) ||
    weatherCode >= 95
  ) {
    return 'rain'
  }
  return detectSeasonByDate(fallbackDate)
}

export function resolveActiveSeason(seasonMode, weatherOverride = null) {
  if (seasonMode === 'off') {
    return 'off'
  }
  if (seasonMode === 'auto') {
    return weatherOverride || detectSeasonByDate()
  }
  if (SEASON_MODES[seasonMode]) {
    return seasonMode
  }
  return detectSeasonByDate()
}

export async function fetchLocalSeasonFromWeather() {
  if (typeof navigator === 'undefined' || !navigator.geolocation) {
    throw new Error('Location access is not supported in this browser.')
  }
  const position = await new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(resolve, reject, { timeout: 8000 })
  })
  const { latitude, longitude } = position.coords
  const url = `https://api.open-meteo.com/v1/forecast?latitude=${encodeURIComponent(latitude)}&longitude=${encodeURIComponent(longitude)}&current_weather=true`
  const response = await fetch(url)
  if (!response.ok) {
    throw new Error('Unable to fetch local weather right now.')
  }
  const payload = await response.json()
  const code = payload?.current_weather?.weathercode
  const temperature = payload?.current_weather?.temperature
  const season = mapWeatherCodeToSeason(code)
  return {
    season,
    temperature: typeof temperature === 'number' ? Math.round(temperature) : null,
  }
}

function createSvgImage(svgMarkup) {
  const image = new Image()
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgMarkup)}`
  return image
}

export function buildParticleImagesForSeason(season) {
  if (season === 'fall') {
    return [
      createSvgImage(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="#d97724" d="M12 2C7 5 4 10 5 15c2 3 5 5 7 7 2-2 5-4 7-7 1-5-2-10-7-13Z"/><path stroke="#7a3408" stroke-width="1.4" d="M12 5v15"/></svg>'
      ),
      createSvgImage(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="#c43e2b" d="M12 2c-4 4-8 8-7 13 1 4 4 6 7 7 3-1 6-3 7-7 1-5-3-9-7-13Z"/><path stroke="#691910" stroke-width="1.4" d="M12 5v15"/></svg>'
      ),
      createSvgImage(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="#e3a83b" d="M12 2C8 6 5 10 6 15c1 3 4 5 6 7 2-2 5-4 6-7 1-5-2-9-6-13Z"/><path stroke="#8a5f12" stroke-width="1.4" d="M12 5v15"/></svg>'
      ),
    ]
  }
  if (season === 'spring') {
    return [
      createSvgImage(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="#f7b7cb" d="M12 3c4 0 8 4 7 9-1 4-4 7-7 9-3-2-6-5-7-9-1-5 3-9 7-9Z"/></svg>'
      ),
      createSvgImage(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="#fde2eb" d="M12 3c3.5 0 7.5 3.5 7 8.5-.5 4-4 7.5-7 9.5-3-2-6.5-5.5-7-9.5-.5-5 3.5-8.5 7-8.5Z"/></svg>'
      ),
    ]
  }
  if (season === 'summer') {
    return [
      createSvgImage(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="7" fill="#ffd966" fill-opacity="0.72"/><circle cx="12" cy="12" r="3" fill="#fff3b0" fill-opacity="0.95"/></svg>'
      ),
    ]
  }
  if (season === 'rain') {
    return [
      createSvgImage(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 28"><path stroke="#8cc4f5" stroke-width="2.2" stroke-linecap="round" d="M9 2 3 26" opacity="0.7"/></svg>'
      ),
    ]
  }
  return null
}

export const SEASON_PARTICLE_CONFIG = {
  winter: {
    snowflakeCount: 85,
    speed: [0.5, 2.1],
    wind: [-0.4, 1.2],
    radius: [1.0, 3.6],
    color: 'rgba(235, 245, 255, 0.85)',
  },
  spring: {
    snowflakeCount: 38,
    speed: [0.4, 1.4],
    wind: [-0.6, 1.8],
    radius: [6, 13],
    color: '#f7b7cb',
  },
  summer: {
    snowflakeCount: 28,
    speed: [0.15, 0.65],
    wind: [-0.35, 0.45],
    radius: [5, 11],
    color: '#ffd966',
  },
  fall: {
    snowflakeCount: 34,
    speed: [0.6, 1.9],
    wind: [-0.8, 2.2],
    radius: [8, 16],
    color: '#d97724',
  },
  rain: {
    snowflakeCount: 110,
    speed: [5.5, 9.5],
    wind: [-1.8, -0.8],
    radius: [6, 12],
    color: '#8cc4f5',
  },
}
