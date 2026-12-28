import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ROUTES, tournamentDetailPath } from '../app/routes'
import { useAuth } from '../context/AuthContext'
import { getTimeControlMeta, TIME_CONTROL_CATEGORIES } from '../features/chess/timeControlMeta'
import {
  formatDateTimeLabel,
  formatDurationMinutes,
  formatGameTime,
  formatTimeLabel,
  resolveTournamentEndIso,
} from '../features/tournaments/tournamentFormatters'
import { gamesApi } from '../services/gamesApi'
import { tournamentsApi } from '../services/tournamentsApi'

const TROPHY_ICON_OPTIONS = ['🏆', '🥇', '👑', '🎖', '⚔', '💎']

const TAB_CURRENT = 'current'
const TAB_SCHEDULE = 'schedule'
const TAB_WATCH = 'watch'
const TAB_CREATE = 'create'

const FORMAT_CARDS = [
  {
    key: 'KNOCKOUT',
    title: 'Knockout',
    icon: '☀',
    description: 'Compete in single-elimination rounds. Winners advance until one champion remains.',
  },
  {
    key: 'ARENA',
    title: 'Arena',
    icon: '🛡',
    description: 'Invite players to an arena and see who can score the most points in the allotted time.',
  },
  {
    key: 'SWISS',
    title: 'Swiss Tournament',
    icon: '🏅',
    description: 'Score-matched pairings avoiding rematches across a fixed number of rounds.',
  },
  {
    key: 'ROUND_ROBIN',
    title: 'Round Robin',
    icon: '♟',
    description: 'Every player meets every other opponent exactly once for balanced standings.',
  },
]

const DURATION_OPTIONS = [
  { label: '30 min', value: 30 },
  { label: '1 hr', value: 60 },
  { label: '2 hrs', value: 120 },
  { label: '3 hrs', value: 180 },
]

function formatStatusCountdown(tournament) {
  if (tournament.status === 'ACTIVE') {
    const minsLeft = Math.max(1, Math.ceil((tournament.seconds_remaining || 0) / 60))
    return `${minsLeft} mins left`
  }
  if (tournament.status === 'REGISTRATION') {
    const minsUntil = Math.max(0, Math.ceil((tournament.seconds_until_start || 0) / 60))
    return minsUntil === 0 ? 'Starting soon' : `Starts in ${minsUntil} min`
  }
  return tournament.status
}

function defaultStartDateParts() {
  const target = new Date(Date.now() + 15 * 60 * 1000)
  const pad = (value) => String(value).padStart(2, '0')
  return {
    date: `${target.getFullYear()}-${pad(target.getMonth() + 1)}-${pad(target.getDate())}`,
    hour: pad(target.getHours()),
    minute: pad(Math.floor(target.getMinutes() / 5) * 5),
  }
}

export default function TournamentsPage() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const initialStart = useMemo(() => defaultStartDateParts(), [])

  const [activeTab, setActiveTab] = useState(TAB_CURRENT)
  const [tournaments, setTournaments] = useState([])
  const [timeControlOptions, setTimeControlOptions] = useState([])
  const [searchQuery, setSearchQuery] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [formatFilter, setFormatFilter] = useState('')
  const [nowClock, setNowClock] = useState(() => new Date())
  const [errorMessage, setErrorMessage] = useState('')

  const [createFormat, setCreateFormat] = useState(null)
  const [name, setName] = useState('')
  const [rules, setRules] = useState('')
  const [trophyName, setTrophyName] = useState('')
  const [trophyIcon, setTrophyIcon] = useState('🏆')
  const [isRated, setIsRated] = useState(true)
  const [pairingLogic, setPairingLogic] = useState('RATING_BASED')
  const [timeControlIndex, setTimeControlIndex] = useState(2)
  const [durationMinutes, setDurationMinutes] = useState(60)
  const [startDate, setStartDate] = useState(initialStart.date)
  const [startHour, setStartHour] = useState(initialStart.hour)
  const [startMinute, setStartMinute] = useState(initialStart.minute)
  const [maxPlayers, setMaxPlayers] = useState(16)
  const [totalRounds, setTotalRounds] = useState(3)
  const [creating, setCreating] = useState(false)

  const loadTournaments = useCallback(async () => {
    try {
      const [data, presets] = await Promise.all([
        tournamentsApi.fetchTournaments(),
        gamesApi.fetchTimeControls(),
      ])
      setTournaments(data)
      if (Array.isArray(presets) && presets.length > 0) {
        setTimeControlOptions(
          presets.map((preset) => ({
            label: preset.label,
            initialSeconds: preset.initial_seconds,
            incrementSeconds: preset.increment_seconds,
          }))
        )
      }
    } catch (error) {
      setErrorMessage(error.message)
    }
  }, [])

  useEffect(() => {
    loadTournaments()
    const intervalId = window.setInterval(() => setNowClock(new Date()), 30000)
    return () => window.clearInterval(intervalId)
  }, [loadTournaments])

  const filteredTournaments = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    return tournaments.filter((item) => {
      if (typeFilter && item.time_control_category !== typeFilter) {
        return false
      }
      if (formatFilter && item.format !== formatFilter) {
        return false
      }
      if (query && !item.name.toLowerCase().includes(query)) {
        return false
      }
      return true
    })
  }, [tournaments, searchQuery, typeFilter, formatFilter])

  const activeTournaments = filteredTournaments.filter((item) => item.status === 'ACTIVE')
  const upcomingTournaments = filteredTournaments.filter((item) => item.status === 'REGISTRATION')
  const scheduledTournaments = filteredTournaments.filter(
    (item) => item.status === 'ACTIVE' || item.status === 'REGISTRATION'
  )
  const scheduleHours = useMemo(() => {
    const baseHour = nowClock.getHours()
    return [0, 1, 2, 3].map((offset) => {
      const date = new Date(nowClock)
      date.setHours(baseHour + offset, 0, 0, 0)
      return date.toLocaleTimeString([], { hour: 'numeric' })
    })
  }, [nowClock])

  const handleCreateSubmit = async (event) => {
    event.preventDefault()
    setErrorMessage('')
    setCreating(true)
    const selectedControl =
      timeControlOptions[Number(timeControlIndex)] || timeControlOptions[0]
    if (!selectedControl) {
      setErrorMessage('Time control presets are still loading. Please try again.')
      setCreating(false)
      return
    }
    const parsedDate = new Date(`${startDate}T${startHour}:${startMinute}:00`)
    if (Number.isNaN(parsedDate.getTime())) {
      setErrorMessage('Please enter a valid start date and time.')
      setCreating(false)
      return
    }
    if (parsedDate.getTime() < Date.now() - 60000) {
      setErrorMessage('Start time must be in the future.')
      setCreating(false)
      return
    }
    const startsAtIso = parsedDate.toISOString()
    try {
      const created = await tournamentsApi.createTournament({
        name,
        rules,
        trophy_name: trophyName,
        trophy_icon: trophyIcon,
        format: createFormat,
        is_rated: isRated,
        pairing_logic: pairingLogic,
        duration_minutes: Number(durationMinutes),
        max_players: Number(maxPlayers),
        total_rounds: Number(totalRounds),
        starts_at: startsAtIso,
        time_control: {
          initial_seconds: selectedControl.initialSeconds,
          increment_seconds: selectedControl.incrementSeconds,
        },
      })
      setName('')
      setRules('')
      setTrophyName('')
      setTrophyIcon('🏆')
      setCreateFormat(null)
      navigate(tournamentDetailPath(created.id))
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setCreating(false)
    }
  }

  const previewSchedule = useMemo(() => {
    const startDateObj = new Date(`${startDate}T${startHour}:${startMinute}:00`)
    if (Number.isNaN(startDateObj.getTime())) {
      return { startLabel: '—', endLabel: '—' }
    }
    const endDateObj = new Date(startDateObj.getTime() + Number(durationMinutes) * 60000)
    return {
      startLabel: formatDateTimeLabel(startDateObj),
      endLabel: formatDateTimeLabel(endDateObj),
    }
  }, [startDate, startHour, startMinute, durationMinutes])

  const renderTournamentRow = (tournament) => {
    const speedMeta = getTimeControlMeta(tournament.time_control_category)
    const endIso = resolveTournamentEndIso(tournament)
    return (
      <Link
        key={tournament.id}
        to={tournamentDetailPath(tournament.id)}
        className="tourn-table-row"
      >
        <div className="muted" style={{ fontSize: '0.8rem', lineHeight: 1.25 }}>
          <div>{formatTimeLabel(tournament.starts_at)}</div>
          <div style={{ fontSize: '0.7rem', opacity: 0.72 }}>to {formatTimeLabel(endIso)}</div>
        </div>
        <div className="tourn-type-cell">
          <span className={`tourn-speed-icon ${speedMeta.speedClass}`}>{speedMeta.icon}</span>
          <strong style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {tournament.name}
          </strong>
        </div>
        <span className="muted">
          {formatGameTime(tournament.initial_seconds, tournament.increment_seconds)}
        </span>
        <span className="muted">{formatDurationMinutes(tournament.duration_minutes)}</span>
        <span className="muted">{formatStatusCountdown(tournament)}</span>
        <span>👤 {tournament.participant_count}</span>
        <span className="btn btn-secondary notification-small-btn" style={{ textAlign: 'center' }}>
          {tournament.is_registered
            ? 'Joined'
            : tournament.status === 'ACTIVE'
              ? 'Watch'
              : tournament.status === 'REGISTRATION' &&
                  nowClock.getTime() < Date.parse(tournament.starts_at)
                ? 'Join'
                : 'Closed'}
        </span>
      </Link>
    )
  }

  const clockLabel = nowClock
    .toLocaleString([], {
      month: 'short',
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    })
    .toUpperCase()

  const hasActiveFilters = Boolean(searchQuery.trim() || typeFilter || formatFilter)

  return (
    <div className="tourn-hub">
      <div className="tourn-hub-header">
        <div className="tourn-hub-header-left">
          <span className="tourn-hub-medal">🏅</span>
          <div>
            <div className="tourn-hub-title-row">
              <h1 className="tourn-hub-title">Tournaments</h1>
              <span className="tourn-hub-clock">{clockLabel}</span>
            </div>
            <p className="tourn-hub-subtitle">
              Compete in live Arena, Swiss, Knockout, and Round Robin events for e-trophies.
            </p>
          </div>
        </div>
        <div className="tourn-hub-header-right">
          <span className="tourn-live-pill">
            <span className="tourn-live-dot" />
            {activeTournaments.length} Live · {upcomingTournaments.length} Upcoming
          </span>
          {activeTab !== TAB_CREATE && (
            <button
              type="button"
              className="btn tourn-header-cta"
              onClick={() => setActiveTab(TAB_CREATE)}
            >
              + Create
            </button>
          )}
        </div>
      </div>

      <div className="tourn-tabs">
        {[
          { key: TAB_CURRENT, icon: '🏅', label: 'Current' },
          { key: TAB_SCHEDULE, icon: '📅', label: 'Schedule' },
          { key: TAB_WATCH, icon: '🔭', label: 'Watch' },
          { key: TAB_CREATE, icon: '＋', label: 'Create' },
        ].map((tab) => (
          <button
            key={tab.key}
            type="button"
            className={`tourn-tab-btn ${activeTab === tab.key ? 'tourn-tab-active' : ''}`}
            onClick={() => setActiveTab(tab.key)}
          >
            <span className="tourn-tab-icon">{tab.icon}</span>
            <span>{tab.label}</span>
          </button>
        ))}
      </div>

      <div className="tourn-hub-body">
        {errorMessage && <div className="alert-error">{errorMessage}</div>}

        {(activeTab === TAB_CURRENT || activeTab === TAB_WATCH) && (
          <>
            <div className="tourn-filter-bar">
              <div className="tourn-search-wrap">
                <span className="tourn-search-icon">🔍</span>
                <input
                  type="text"
                  placeholder="Search tournaments..."
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                />
              </div>
              <select
                className="tourn-filter-select"
                value={typeFilter}
                onChange={(event) => setTypeFilter(event.target.value)}
              >
                <option value="">All Types</option>
                {TIME_CONTROL_CATEGORIES.map((category) => (
                  <option key={category.key} value={category.key}>
                    {category.label}
                  </option>
                ))}
              </select>
              <select
                className="tourn-filter-select"
                value={formatFilter}
                onChange={(event) => setFormatFilter(event.target.value)}
              >
                <option value="">All Formats</option>
                <option value="ARENA">Arena</option>
                <option value="SWISS">Swiss</option>
                <option value="KNOCKOUT">Knockout</option>
                <option value="ROUND_ROBIN">Round Robin</option>
              </select>
              {hasActiveFilters && (
                <button
                  type="button"
                  className="btn btn-secondary notification-small-btn"
                  onClick={() => {
                    setSearchQuery('')
                    setTypeFilter('')
                    setFormatFilter('')
                  }}
                >
                  Clear
                </button>
              )}
            </div>

            <div className="tourn-table-header">
              <span>Time</span>
              <span>Type</span>
              <span>Game Time</span>
              <span>Duration</span>
              <span>Status</span>
              <span>Players</span>
              <span />
            </div>

            {activeTab === TAB_WATCH ? (
              activeTournaments.length === 0 ? (
                <div className="tourn-empty-state">
                  <div className="tourn-empty-icon">🔭</div>
                  <h3>No Live Tournaments Right Now</h3>
                  <p className="muted">
                    Check the Current or Schedule tabs, or host your own live tournament.
                  </p>
                  <button
                    type="button"
                    className="btn"
                    onClick={() => setActiveTab(TAB_CREATE)}
                  >
                    + Create Tournament
                  </button>
                </div>
              ) : (
                activeTournaments.map(renderTournamentRow)
              )
            ) : (
              <>
                {activeTournaments.map(renderTournamentRow)}
                <div className="tourn-now-divider">
                  <span className="tourn-now-label">
                    {nowClock.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}
                  </span>
                  <div className="tourn-now-line" />
                </div>
                {upcomingTournaments.length === 0 && activeTournaments.length === 0 ? (
                  <div className="tourn-empty-state">
                    <div className="tourn-empty-icon">🏆</div>
                    <h3>No Tournaments Scheduled Yet</h3>
                    <p className="muted">
                      {hasActiveFilters
                        ? 'No tournaments match your current search filters.'
                        : 'Anyone can host a tournament with custom rules, formats, and e-trophies.'}
                    </p>
                    <div className="row-actions" style={{ justifyContent: 'center' }}>
                      {hasActiveFilters && (
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() => {
                            setSearchQuery('')
                            setTypeFilter('')
                            setFormatFilter('')
                          }}
                        >
                          Clear Filters
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn"
                        onClick={() => setActiveTab(TAB_CREATE)}
                      >
                        + Create Tournament
                      </button>
                    </div>
                  </div>
                ) : (
                  upcomingTournaments.map(renderTournamentRow)
                )}
              </>
            )}
          </>
        )}

        {activeTab === TAB_SCHEDULE && (
          <div className="tourn-schedule-grid">
            <div className="tourn-schedule-hours">
              {scheduleHours.map((hourLabel) => (
                <span key={hourLabel}>{hourLabel}</span>
              ))}
            </div>
            {scheduledTournaments.length === 0 ? (
              <p className="muted" style={{ padding: '1rem 0' }}>
                No scheduled tournaments yet.
              </p>
            ) : (
              scheduledTournaments.map((tournament) => {
                const speedMeta = getTimeControlMeta(tournament.time_control_category)
                return (
                  <Link
                    key={tournament.id}
                    to={tournamentDetailPath(tournament.id)}
                    className={`tourn-schedule-bar ${speedMeta.barClass}`}
                  >
                    <span className={`tourn-speed-icon ${speedMeta.speedClass}`}>
                      {speedMeta.icon}
                    </span>
                    <div>
                      <strong>{tournament.name}</strong>
                      <div className="muted" style={{ fontSize: '0.78rem' }}>
                        👤 {tournament.participant_count} · {tournament.format.replaceAll('_', ' ')} ·{' '}
                        {formatGameTime(tournament.initial_seconds, tournament.increment_seconds)} ·{' '}
                        {formatTimeLabel(tournament.starts_at)} –{' '}
                        {formatTimeLabel(resolveTournamentEndIso(tournament))}
                      </div>
                    </div>
                  </Link>
                )
              })
            )}
          </div>
        )}

        {activeTab === TAB_CREATE && (
          !user ? (
            <div className="card" style={{ maxWidth: '520px', margin: '1rem auto' }}>
              <h3 style={{ marginTop: 0 }}>Sign In Required</h3>
              <p className="muted">
                Sign in or create an account to host your own tournament with custom rules and e-trophies.
              </p>
              <Link to={ROUTES.AUTH} className="btn">
                Sign In / Register
              </Link>
            </div>
          ) : !createFormat ? (
            <div className="tourn-create-cards">
              <p className="muted" style={{ textAlign: 'center', margin: 0 }}>
                Select the kind of tournament you&apos;d like to create:
              </p>
              {FORMAT_CARDS.map((card) => (
                <button
                  key={card.key}
                  type="button"
                  className="tourn-create-card"
                  onClick={() => setCreateFormat(card.key)}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.9rem' }}>
                    <span style={{ fontSize: '1.9rem' }}>{card.icon}</span>
                    <div>
                      <strong style={{ fontSize: '1.05rem' }}>{card.title}</strong>
                      <div className="muted" style={{ fontSize: '0.84rem', marginTop: '0.2rem' }}>
                        {card.description}
                      </div>
                    </div>
                  </div>
                  <span className="muted" style={{ fontSize: '1.3rem' }}>›</span>
                </button>
              ))}
            </div>
          ) : (
            <form className="tourn-create-form" onSubmit={handleCreateSubmit}>
              <div className="section-header" style={{ marginBottom: '0.9rem' }}>
                <h2 style={{ margin: 0 }}>
                  New {createFormat.replaceAll('_', ' ')} Tournament
                </h2>
                <button
                  type="button"
                  className="btn btn-secondary notification-small-btn"
                  onClick={() => setCreateFormat(null)}
                >
                  Change Format
                </button>
              </div>

              <div className="form-group">
                <label htmlFor="tourn-name">Tournament Name</label>
                <input
                  id="tourn-name"
                  type="text"
                  required
                  minLength={3}
                  maxLength={120}
                  placeholder="Title"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                />
              </div>

              <div className="form-group">
                <label htmlFor="tourn-rules">Tournament Rules</label>
                <textarea
                  id="tourn-rules"
                  rows={2}
                  maxLength={1500}
                  placeholder="e.g. Standard chess rules, fair play required, no engine assistance..."
                  value={rules}
                  onChange={(event) => setRules(event.target.value)}
                />
              </div>

              <div className="row-actions">
                <div className="form-group" style={{ flex: 1 }}>
                  <label htmlFor="tourn-trophy-name">E-Trophy Name</label>
                  <input
                    id="tourn-trophy-name"
                    type="text"
                    maxLength={80}
                    placeholder="e.g. Weekend Champion Cup"
                    value={trophyName}
                    onChange={(event) => setTrophyName(event.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="tourn-trophy-icon">Trophy Icon</label>
                  <div className="row-actions" id="tourn-trophy-icon">
                    {TROPHY_ICON_OPTIONS.map((icon) => (
                      <button
                        key={icon}
                        type="button"
                        className={`btn notification-small-btn ${
                          trophyIcon === icon ? '' : 'btn-secondary'
                        }`}
                        onClick={() => setTrophyIcon(icon)}
                      >
                        {icon}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div className="form-group">
                <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={isRated}
                    onChange={(event) => setIsRated(event.target.checked)}
                  />
                  Rated Tournament
                </label>
              </div>

              <div className="form-group">
                <label htmlFor="tourn-pairing-logic">Pairing Logic</label>
                <select
                  id="tourn-pairing-logic"
                  value={pairingLogic}
                  onChange={(event) => setPairingLogic(event.target.value)}
                >
                  <option value="RATING_BASED">Rating-based</option>
                  <option value="RANDOM">Random</option>
                </select>
              </div>

              <div className="row-actions">
                <div className="form-group" style={{ flex: 1 }}>
                  <label htmlFor="tourn-tc">Time Control</label>
                  <select
                    id="tourn-tc"
                    value={timeControlIndex}
                    onChange={(event) => setTimeControlIndex(event.target.value)}
                  >
                    {timeControlOptions.map((option, index) => (
                      <option key={option.label} value={index}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label htmlFor="tourn-duration">Duration</label>
                  <select
                    id="tourn-duration"
                    value={durationMinutes}
                    onChange={(event) => setDurationMinutes(event.target.value)}
                  >
                    {DURATION_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="row-actions">
                <div className="form-group" style={{ flex: 1.4 }}>
                  <label htmlFor="tourn-date">Start Date</label>
                  <input
                    id="tourn-date"
                    type="date"
                    required
                    value={startDate}
                    onChange={(event) => setStartDate(event.target.value)}
                  />
                </div>
                <div className="form-group" style={{ flex: 0.8 }}>
                  <label htmlFor="tourn-hour">Hour</label>
                  <input
                    id="tourn-hour"
                    type="number"
                    min="0"
                    max="23"
                    value={startHour}
                    onChange={(event) => setStartHour(event.target.value)}
                    onBlur={(event) => {
                      const numeric = Math.max(0, Math.min(23, Number(event.target.value) || 0))
                      setStartHour(String(numeric).padStart(2, '0'))
                    }}
                  />
                </div>
                <div className="form-group" style={{ flex: 0.8 }}>
                  <label htmlFor="tourn-minute">Minute</label>
                  <input
                    id="tourn-minute"
                    type="number"
                    min="0"
                    max="59"
                    value={startMinute}
                    onChange={(event) => setStartMinute(event.target.value)}
                    onBlur={(event) => {
                      const numeric = Math.max(0, Math.min(59, Number(event.target.value) || 0))
                      setStartMinute(String(numeric).padStart(2, '0'))
                    }}
                  />
                </div>
              </div>

              <div className="tourn-rules-box" style={{ marginBottom: '0.9rem' }}>
                <strong>Starts:</strong> {previewSchedule.startLabel} · <strong>Ends:</strong>{' '}
                {previewSchedule.endLabel} ({formatDurationMinutes(Number(durationMinutes))})
              </div>

              <div className="row-actions">
                <div className="form-group" style={{ flex: 1 }}>
                  <label htmlFor="tourn-max">Max Players</label>
                  <input
                    id="tourn-max"
                    type="number"
                    min="2"
                    max="128"
                    value={maxPlayers}
                    onChange={(event) => setMaxPlayers(event.target.value)}
                  />
                </div>
                {createFormat !== 'ROUND_ROBIN' && createFormat !== 'KNOCKOUT' && (
                  <div className="form-group" style={{ flex: 1 }}>
                    <label htmlFor="tourn-rounds">Rounds</label>
                    <input
                      id="tourn-rounds"
                      type="number"
                      min="1"
                      max="20"
                      value={totalRounds}
                      onChange={(event) => setTotalRounds(event.target.value)}
                    />
                  </div>
                )}
              </div>

              <button type="submit" className="btn tourn-cta-btn" disabled={creating}>
                {creating ? 'Creating...' : 'Create Tournament'}
              </button>
            </form>
          )
        )}
      </div>
    </div>
  )
}
