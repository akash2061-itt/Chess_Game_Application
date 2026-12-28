import { useMemo } from 'react'
import Snowfall from 'react-snowfall'
import {
  buildParticleImagesForSeason,
  SEASON_PARTICLE_CONFIG,
} from '../features/chess/seasonalThemes'

export default function SeasonalWeatherEffect({ season }) {
  const particleConfig = SEASON_PARTICLE_CONFIG[season]
  const particleImages = useMemo(
    () => (particleConfig ? buildParticleImagesForSeason(season) : null),
    [season, particleConfig]
  )

  if (!particleConfig || season === 'off') {
    return null
  }

  return (
    <div className="weather-overlay" aria-hidden="true">
      <Snowfall
        key={season}
        snowflakeCount={particleConfig.snowflakeCount}
        speed={particleConfig.speed}
        wind={particleConfig.wind}
        radius={particleConfig.radius}
        color={particleConfig.color}
        images={particleImages || undefined}
        style={{
          position: 'fixed',
          inset: 0,
          width: '100vw',
          height: '100vh',
        }}
      />
    </div>
  )
}
