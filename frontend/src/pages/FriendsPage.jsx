import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { RELATIONSHIP_STATUS } from '../app/constants'
import { gameRoomPath, playerProfilePath } from '../app/routes'
import { createFriendChallenge } from '../features/social/challengeFriend'
import { socialApi } from '../services/socialApi'

export default function FriendsPage() {
  const navigate = useNavigate()
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [friendsData, setFriendsData] = useState({
    friends: [],
    incoming_requests: [],
    outgoing_requests: [],
    blocked_users: [],
  })
  const [invitations, setInvitations] = useState({ incoming: [], outgoing: [] })
  const [challengeIsRated, setChallengeIsRated] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [statusMessage, setStatusMessage] = useState('')

  const loadSocialState = useCallback(async () => {
    try {
      const [friendsPayload, invitationsPayload] = await Promise.all([
        socialApi.fetchFriends(),
        socialApi.fetchInvitations(),
      ])
      setFriendsData(friendsPayload)
      setInvitations(invitationsPayload)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }, [])

  const runSearch = useCallback(async (queryText) => {
    try {
      const results = await socialApi.searchPlayers(queryText)
      setSearchResults(results)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }, [])

  useEffect(() => {
    loadSocialState()
    runSearch('')
  }, [loadSocialState, runSearch])

  const handleSearchSubmit = (event) => {
    event.preventDefault()
    setErrorMessage('')
    runSearch(searchQuery)
  }

  const handleAddFriend = async (playerId) => {
    setErrorMessage('')
    setStatusMessage('')
    try {
      await socialApi.sendFriendRequest(playerId)
      setStatusMessage('Friend request sent.')
      await Promise.all([loadSocialState(), runSearch(searchQuery)])
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleRequestAction = async (requestId, action) => {
    setErrorMessage('')
    try {
      await socialApi.respondFriendRequest(requestId, action)
      await Promise.all([loadSocialState(), runSearch(searchQuery)])
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleRemoveFriend = async (friendId) => {
    setErrorMessage('')
    try {
      await socialApi.removeFriend(friendId)
      await Promise.all([loadSocialState(), runSearch(searchQuery)])
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleBlockPlayer = async (playerId) => {
    setErrorMessage('')
    try {
      await socialApi.blockPlayer(playerId)
      await Promise.all([loadSocialState(), runSearch(searchQuery)])
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleChallengeFriend = async (friendId) => {
    setErrorMessage('')
    setStatusMessage('')
    try {
      const createdGame = await createFriendChallenge({
        friendId,
        isRated: challengeIsRated,
      })
      navigate(gameRoomPath(createdGame.game_id))
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleInvitationAction = async (invitationId, action) => {
    setErrorMessage('')
    try {
      const result = await socialApi.respondGameInvitation(invitationId, action)
      await loadSocialState()
      if (action === 'accept' && result.game_id) {
        navigate(gameRoomPath(result.game_id))
      }
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  return (
    <div>
      <div className="page-banner">
        <div className="page-banner-title">
          <span className="page-banner-icon" aria-hidden="true">🤝</span>
          <div>
            <h2>Friends & Players</h2>
            <p className="muted">Search opponents, manage friend requests, and send live game challenges.</p>
          </div>
        </div>
        <span className="badge badge-active">{friendsData.friends.length} Friends</span>
      </div>

      <div className="social-grid">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Find Players</h3>
        <form onSubmit={handleSearchSubmit} className="row-actions" style={{ marginBottom: '0.85rem' }}>
          <input
            type="text"
            placeholder="Search by username..."
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            style={{ flex: 1 }}
          />
          <button type="submit" className="btn">
            Search
          </button>
        </form>

        {errorMessage && <div className="alert-error">{errorMessage}</div>}
        {statusMessage && <div className="alert-success">{statusMessage}</div>}

        <div className="social-list">
          {searchResults.length === 0 ? (
            <p className="muted" style={{ margin: 0 }}>
              No matching players found.
            </p>
          ) : (
            searchResults.map((player) => (
              <div key={player.id} className="social-row">
                <div>
                  <Link to={playerProfilePath(player.id)}>
                    <strong>{player.username}</strong>
                  </Link>{' '}
                  <span className="muted">({player.rating})</span>
                </div>
                <div className="row-actions">
                  {player.relationship_status === RELATIONSHIP_STATUS.NONE && (
                    <button
                      type="button"
                      className="btn notification-small-btn"
                      onClick={() => handleAddFriend(player.id)}
                    >
                      Add Friend
                    </button>
                  )}
                  {player.relationship_status !== RELATIONSHIP_STATUS.NONE && (
                    <span className="badge">{player.relationship_status.replaceAll('_', ' ')}</span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="side-column">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Game Invitations ({invitations.incoming.length})</h3>
          {invitations.incoming.length === 0 ? (
            <p className="muted" style={{ margin: 0 }}>
              No pending game invitations.
            </p>
          ) : (
            <div className="social-list">
              {invitations.incoming.map((invite) => (
                <div key={invite.id} className="social-row">
                  <div>
                    <strong>{invite.sender.username}</strong>{' '}
                    <span className="muted">{invite.time_control_category}</span>{' '}
                    <span className={`badge ${invite.is_rated ? 'badge-active' : ''}`}>
                      {invite.is_rated ? 'RATED' : 'CASUAL'}
                    </span>
                  </div>
                  <div className="row-actions">
                    <button
                      type="button"
                      className="btn notification-small-btn"
                      onClick={() => handleInvitationAction(invite.id, 'accept')}
                    >
                      Join
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary notification-small-btn"
                      onClick={() => handleInvitationAction(invite.id, 'decline')}
                    >
                      Decline
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Friend Requests ({friendsData.incoming_requests.length})</h3>
          {friendsData.incoming_requests.length === 0 ? (
            <p className="muted" style={{ margin: 0 }}>
              No incoming requests.
            </p>
          ) : (
            <div className="social-list">
              {friendsData.incoming_requests.map((request) => (
                <div key={request.id} className="social-row">
                  <Link to={playerProfilePath(request.player.id)}>
                    <strong>{request.player.username}</strong> ({request.player.rating})
                  </Link>
                  <div className="row-actions">
                    <button
                      type="button"
                      className="btn notification-small-btn"
                      onClick={() => handleRequestAction(request.id, 'accept')}
                    >
                      Accept
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary notification-small-btn"
                      onClick={() => handleRequestAction(request.id, 'decline')}
                    >
                      Decline
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {friendsData.outgoing_requests.length > 0 && (
            <div style={{ marginTop: '0.85rem' }}>
              <strong style={{ fontSize: '0.88rem' }}>Sent Requests</strong>
              <div className="social-list" style={{ marginTop: '0.4rem' }}>
                {friendsData.outgoing_requests.map((request) => (
                  <div key={request.id} className="social-row">
                    <span>{request.player.username}</span>
                    <button
                      type="button"
                      className="btn btn-secondary notification-small-btn"
                      onClick={() => handleRequestAction(request.id, 'cancel')}
                    >
                      Cancel
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="card">
          <div className="section-header" style={{ marginBottom: '0.6rem' }}>
            <h3 style={{ margin: 0 }}>Friends ({friendsData.friends.length})</h3>
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.82rem', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={challengeIsRated}
                onChange={(event) => setChallengeIsRated(event.target.checked)}
              />
              Rated
            </label>
          </div>
          {friendsData.friends.length === 0 ? (
            <p className="muted" style={{ margin: 0 }}>
              You have not added any friends yet.
            </p>
          ) : (
            <div className="social-list">
              {friendsData.friends.map((entry) => (
                <div key={entry.id} className="social-row">
                  <div>
                    <Link to={playerProfilePath(entry.player.id)}>
                      <strong>{entry.player.username}</strong>
                    </Link>{' '}
                    <span className="muted">({entry.player.rating})</span>
                  </div>
                  <div className="row-actions">
                    <button
                      type="button"
                      className="btn notification-small-btn"
                      onClick={() => handleChallengeFriend(entry.player.id)}
                    >
                      Play
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary notification-small-btn"
                      onClick={() => handleRemoveFriend(entry.player.id)}
                    >
                      Remove
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger notification-small-btn"
                      onClick={() => handleBlockPlayer(entry.player.id)}
                    >
                      Block
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
    </div>
  )
}
