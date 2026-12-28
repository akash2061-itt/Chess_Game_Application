import { useEffect, useState } from 'react'
import { socialApi } from '../services/socialApi'

export default function GameInviteModal({ gameId, onClose }) {
  const [friends, setFriends] = useState([])
  const [invitedIds, setInvitedIds] = useState({})
  const [errorMessage, setErrorMessage] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    socialApi
      .fetchFriends()
      .then((data) => {
        if (active) {
          setFriends(data.friends || [])
        }
      })
      .catch((error) => {
        if (active) {
          setErrorMessage(error.message)
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })
    return () => {
      active = false
    }
  }, [])

  const handleInvite = async (friendId) => {
    setErrorMessage('')
    try {
      await socialApi.sendGameInvitation(gameId, friendId)
      setInvitedIds((previous) => ({ ...previous, [friendId]: true }))
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-label="Invite a friend">
      <div className="card modal-card">
        <div className="section-header" style={{ marginBottom: '0.75rem' }}>
          <h3 style={{ margin: 0 }}>Invite Friend</h3>
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Close
          </button>
        </div>

        {errorMessage && <div className="alert-error">{errorMessage}</div>}

        {loading ? (
          <p className="muted">Loading friends...</p>
        ) : friends.length === 0 ? (
          <p className="muted">No friends added yet. Visit the Friends page to add players.</p>
        ) : (
          <div className="social-list">
            {friends.map((entry) => {
              const player = entry.player
              const alreadyInvited = Boolean(invitedIds[player.id])
              return (
                <div key={entry.id} className="social-row">
                  <div>
                    <strong>{player.username}</strong>{' '}
                    <span className="muted">({player.rating})</span>
                  </div>
                  <button
                    type="button"
                    className={`btn ${alreadyInvited ? 'btn-secondary' : ''}`}
                    disabled={alreadyInvited}
                    onClick={() => handleInvite(player.id)}
                  >
                    {alreadyInvited ? 'Invited' : 'Invite'}
                  </button>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
