import { useCallback, useEffect, useState } from 'react'
import { LEADERBOARD_PERIODS } from '../app/constants'
import RatingBadgesRow from '../components/RatingBadgesRow'
import { useAuth } from '../context/AuthContext'
import { TIME_CONTROL_CATEGORIES } from '../features/chess/timeControlMeta'
import { ratingsApi } from '../services/ratingsApi'

const CATEGORY_TABS = [
  { key: '', label: 'Overall' },
  ...TIME_CONTROL_CATEGORIES.map(({ key, label }) => ({ key, label })),
]

export default function LeaderboardPage() {
  const { user } = useAuth()
  const [period, setPeriod] = useState('global')
  const [category, setCategory] = useState('')
  const [entries, setEntries] = useState([])
  const [statistics, setStatistics] = useState(null)
  const [errorMessage, setErrorMessage] = useState('')
  const [isLoading, setIsLoading] = useState(true)

  const loadLeaderboard = useCallback(async (selectedPeriod, selectedCategory) => {
    setIsLoading(true)
    setErrorMessage('')
    try {
      const response = await ratingsApi.fetchLeaderboard(selectedPeriod, selectedCategory)
      setEntries(response.entries)
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    loadLeaderboard(period, category)
  }, [period, category, loadLeaderboard])

  useEffect(() => {
    if (!user) {
      setStatistics(null)
      return
    }
    ratingsApi
      .fetchMyStatistics(category)
      .then(setStatistics)
      .catch(() => {})
  }, [user, category])

  const activeCategoryLabel =
    CATEGORY_TABS.find((item) => item.key === category)?.label || 'Overall'

  return (
    <div>
      {errorMessage && <div className="alert-error">{errorMessage}</div>}

      {statistics && (
        <div className="card">
          <h2 style={{ marginTop: 0 }}>My Statistics ({activeCategoryLabel})</h2>
          <div className="stats-grid">
            <div className="stat-box">
              <div className="stat-value">{statistics.current_rating}</div>
              <div className="muted">Current Elo</div>
            </div>
            <div className="stat-box">
              <div className="stat-value">{statistics.peak_rating}</div>
              <div className="muted">Peak Elo</div>
            </div>
            <div className="stat-box">
              <div className="stat-value">{statistics.total_games}</div>
              <div className="muted">Completed Games</div>
            </div>
            <div className="stat-box">
              <div className="stat-value">
                {statistics.wins} / {statistics.losses} / {statistics.draws}
              </div>
              <div className="muted">W / L / D</div>
            </div>
            <div className="stat-box">
              <div className="stat-value">{statistics.win_rate}%</div>
              <div className="muted">Win Rate</div>
            </div>
          </div>
          <RatingBadgesRow ratings={statistics.ratings} style={{ marginTop: '0.85rem' }} />
        </div>
      )}

      <div className="card">
        <div className="section-header" style={{ flexWrap: 'wrap', gap: '0.6rem' }}>
          <h2 style={{ margin: 0 }}>Leaderboard ({activeCategoryLabel})</h2>
          <div className="row-actions" style={{ flexWrap: 'wrap' }}>
            {LEADERBOARD_PERIODS.map((tab) => (
              <button
                key={tab.key}
                type="button"
                className={`btn ${period === tab.key ? '' : 'btn-secondary'}`}
                onClick={() => setPeriod(tab.key)}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="row-actions" style={{ marginBottom: '0.85rem', flexWrap: 'wrap' }}>
          {CATEGORY_TABS.map((tab) => (
            <button
              key={tab.key || 'ALL'}
              type="button"
              className={`btn notification-small-btn ${category === tab.key ? '' : 'btn-secondary'}`}
              onClick={() => setCategory(tab.key)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {isLoading ? (
          <p className="muted">Loading rankings...</p>
        ) : entries.length === 0 ? (
          <p className="muted">No ranked games recorded for this period yet.</p>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Rank</th>
                <th>Player</th>
                <th>{activeCategoryLabel} Rating</th>
                <th>W / L / D</th>
                <th>Rated Games</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.player_id}>
                  <td><strong>#{entry.rank}</strong></td>
                  <td>
                    {entry.username}{' '}
                    {entry.country && <span className="muted">({entry.country})</span>}
                  </td>
                  <td><strong>{entry.rating}</strong></td>
                  <td>
                    {entry.wins} / {entry.losses} / {entry.draws}
                  </td>
                  <td>{entry.total_games}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
