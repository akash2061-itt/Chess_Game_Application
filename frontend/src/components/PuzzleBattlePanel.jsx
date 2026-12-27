import { Link } from 'react-router-dom'
import { ROUTES } from '../app/routes'

function formatClock(seconds) {
  const safe = Math.max(0, Number(seconds) || 0)
  const mins = Math.floor(safe / 60)
  const secs = safe % 60
  return `${mins}:${String(secs).padStart(2, '0')}`
}

function renderStrikes(strikes = 0, maxStrikes = 3) {
  return Array.from({ length: maxStrikes }).map((_, idx) => (
    <span
      key={idx}
      className={`battle-strike-dot ${idx < strikes ? 'battle-strike-hit' : ''}`}
    >
      {idx < strikes ? '✕' : '○'}
    </span>
  ))
}

function formatResultReason(reason) {
  if (reason === 'STRIKES') {
    return '3 Strikes'
  }
  if (reason === 'TIMEOUT') {
    return 'Time Up'
  }
  if (reason === 'FORFEIT') {
    return 'Forfeit'
  }
  return 'Tie Score'
}

export default function PuzzleBattlePanel({
  user,
  battle,
  battleWaitSeconds,
  isBusy,
  attemptResult,
  coachText,
  errorMessage,
  onJoinQueue,
  onLeaveQueue,
  onResign,
}) {
  const maxStrikes = battle?.max_strikes || 3

  return (
    <div className="card battle-panel">
      <div className="section-header" style={{ marginBottom: 0 }}>
        <h2 className="battle-title">
          <span>⚔</span>
          <span>Puzzle Battle</span>
        </h2>
        <span className={`badge ${battle?.status === 'ACTIVE' ? 'badge-active' : ''}`}>
          {battle?.status === 'ACTIVE'
            ? formatClock(battle.seconds_remaining)
            : '1v1 Online'}
        </span>
      </div>

      {errorMessage && (
        <div className="alert-error" style={{ marginBottom: 0 }}>
          {errorMessage}
        </div>
      )}

      {!user ? (
        <div className="battle-gate-box">
          <strong>Online Opponents Only</strong>
          <p className="muted" style={{ margin: '0.35rem 0 0.9rem', fontSize: '0.88rem' }}>
            Puzzle Battle matches two signed-in players live on the same puzzle queue with a 3-minute clock and 3 strikes.
          </p>
          <Link to={ROUTES.AUTH} className="btn battle-full-btn">
            Sign In to Battle
          </Link>
        </div>
      ) : !battle || battle.status === 'CANCELLED' ? (
        <>
          <div className="battle-rules-grid">
            <div className="battle-rule-chip">
              <strong>3:00</strong>
              <span className="muted">Timer</span>
            </div>
            <div className="battle-rule-chip">
              <strong>3 Strikes</strong>
              <span className="muted">Max Misses</span>
            </div>
            <div className="battle-rule-chip">
              <strong>Live 1v1</strong>
              <span className="muted">Same Queue</span>
            </div>
          </div>
          <p className="muted" style={{ margin: 0, fontSize: '0.88rem' }}>
            Race an online opponent on identical tactics. Three wrong moves and you&apos;re out!
          </p>
          <button
            type="button"
            className="btn battle-full-btn"
            disabled={isBusy}
            onClick={onJoinQueue}
          >
            {isBusy ? 'Matching...' : 'Find Online Opponent'}
          </button>
        </>
      ) : battle.status === 'WAITING' ? (
        <div className="battle-waiting-box">
          <strong>Searching for an online opponent...</strong>
          <span className="muted" style={{ fontSize: '0.86rem' }}>
            Waiting: {formatClock(battleWaitSeconds)} · Share this page or wait for another player to join.
          </span>
          <button
            type="button"
            className="btn btn-danger battle-full-btn"
            disabled={isBusy}
            onClick={onLeaveQueue}
          >
            Cancel Search
          </button>
        </div>
      ) : (
        <>
          <div className="battle-scoreboard">
            <div className="battle-player-card battle-player-you">
              <div className="battle-player-meta">
                <strong>{battle.you?.username || 'You'}</strong>
                <span className="muted">{battle.you?.rating ?? 1200} Elo</span>
              </div>
              <div className="battle-player-score">{battle.you?.score ?? 0}</div>
              <div className="battle-strikes-row">
                {renderStrikes(battle.you?.strikes ?? 0, maxStrikes)}
              </div>
            </div>
            <span className="battle-vs-label">VS</span>
            <div className="battle-player-card">
              <div className="battle-player-meta">
                <strong>{battle.opponent?.username || 'Opponent'}</strong>
                <span className="muted">{battle.opponent?.rating ?? 1200} Elo</span>
              </div>
              <div className="battle-player-score">{battle.opponent?.score ?? 0}</div>
              <div className="battle-strikes-row">
                {renderStrikes(battle.opponent?.strikes ?? 0, maxStrikes)}
              </div>
            </div>
          </div>

          {battle.status === 'COMPLETED' ? (
            <>
              <div
                className={
                  battle.outcome === 'WIN'
                    ? 'alert-success'
                    : battle.outcome === 'LOSS'
                      ? 'alert-error'
                      : 'tourn-rules-box'
                }
                style={{ marginBottom: 0, textAlign: 'center' }}
              >
                <strong style={{ fontSize: '1.05rem' }}>
                  {battle.outcome === 'WIN'
                    ? 'Victory!'
                    : battle.outcome === 'LOSS'
                      ? 'Defeat'
                      : 'Draw!'}
                </strong>
                <div style={{ fontSize: '0.86rem', marginTop: '0.2rem' }}>
                  {battle.you?.score ?? 0} – {battle.opponent?.score ?? 0} ·{' '}
                  {formatResultReason(battle.result_reason)}
                </div>
              </div>
              <button
                type="button"
                className="btn battle-full-btn"
                disabled={isBusy}
                onClick={onJoinQueue}
              >
                Find New Battle
              </button>
            </>
          ) : (
            <>
              <div className="puzzle-coach-row">
                <div className="puzzle-coach-avatar">🧑‍🏫</div>
                <div
                  className={`puzzle-coach-bubble ${
                    attemptResult
                      ? attemptResult.correct || attemptResult.status === 'CONTINUE'
                        ? 'puzzle-coach-solved'
                        : 'puzzle-coach-retry'
                      : ''
                  }`}
                >
                  <div className="puzzle-coach-status">
                    {battle.you?.finished
                      ? 'Waiting for opponent'
                      : attemptResult
                        ? attemptResult.correct
                          ? '✓ Solved'
                          : attemptResult.status === 'CONTINUE'
                            ? '✓ Good move'
                            : '✕ Strike!'
                        : 'Coach'}
                  </div>
                  <div>
                    {battle.you?.finished
                      ? `You reached ${battle.you.strikes}/${maxStrikes} strikes. Waiting for ${battle.opponent?.username || 'opponent'} to finish.`
                      : coachText}
                  </div>
                </div>
              </div>

              <button
                type="button"
                className="btn btn-danger battle-full-btn"
                disabled={isBusy}
                onClick={onResign}
              >
                Resign Battle
              </button>
            </>
          )}
        </>
      )}
    </div>
  )
}
