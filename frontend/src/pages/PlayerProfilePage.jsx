import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { RELATIONSHIP_STATUS } from '../app/constants'
import { gameRoomPath, ROUTES } from '../app/routes'
import RatingBadgesRow from '../components/RatingBadgesRow'
import TrophyShowcase from '../components/TrophyShowcase'
import { useAuth } from '../context/AuthContext'
import { createFriendChallenge } from '../features/social/challengeFriend'
import { socialApi } from '../services/socialApi'

export default function PlayerProfilePage() {
  const { playerId } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const [profile, setProfile] = useState(null)
  const [challengeIsRated, setChallengeIsRated] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [statusMessage, setStatusMessage] = useState('')

  const loadProfile = useCallback(async () => {
    try {
      const data = await socialApi.fetchPlayerProfile(playerId)
      setProfile(data)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }, [playerId])

  useEffect(() => {
    loadProfile()
  }, [loadProfile])

  const handleAddFriend = async () => {
    setErrorMessage('')
    setStatusMessage('')
    try {
      await socialApi.sendFriendRequest(Number(playerId))
      setStatusMessage('Friend request sent.')
      await loadProfile()
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleRemoveFriend = async () => {
    setErrorMessage('')
    try {
      await socialApi.removeFriend(Number(playerId))
      setStatusMessage('Removed from friends.')
      await loadProfile()
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handlePlayFriend = async () => {
    setErrorMessage('')
    try {
      const createdGame = await createFriendChallenge({
        friendId: Number(playerId),
        isRated: challengeIsRated,
      })
      navigate(gameRoomPath(createdGame.game_id))
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleBlock = async () => {
    setErrorMessage('')
    try {
      await socialApi.blockPlayer(Number(playerId))
      setStatusMessage('Player blocked.')
      await loadProfile()
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  if (!profile) {
    return (
      <div className="card">
        {errorMessage ? <div className="alert-error">{errorMessage}</div> : <p className="muted">Loading profile...</p>}
      </div>
    )
  }

  const isOwnProfile = user && Number(user.id) === Number(profile.id)

  return (
    <div style={{ maxWidth: '640px', margin: '0 auto' }}>
    <div className="card">
      <div className="section-header" style={{ marginBottom: '0.75rem' }}>
        <div>
          <h2 style={{ margin: 0 }}>{profile.username}</h2>
          <span className="muted">
            Rating: <strong>{profile.rating}</strong>
            {profile.country ? ` · ${profile.country}` : ''}
          </span>
        </div>
        <Link to={ROUTES.FRIENDS} className="btn btn-secondary">
          Back to Friends
        </Link>
      </div>

      {errorMessage && <div className="alert-error">{errorMessage}</div>}
      {statusMessage && <div className="alert-success">{statusMessage}</div>}

      <p>{profile.bio || 'No bio added yet.'}</p>

      <div className="row-actions" style={{ marginBottom: '0.75rem', flexWrap: 'wrap' }}>
        <span className="badge">Games Played: {profile.games_played}</span>
        <span className="badge badge-active">Wins: {profile.wins}</span>
      </div>

      <RatingBadgesRow ratings={profile.ratings} style={{ marginBottom: '1rem' }} />

      {user && !isOwnProfile && (
        <div className="row-actions">
          {profile.relationship_status !== RELATIONSHIP_STATUS.BLOCKED &&
            profile.relationship_status !== RELATIONSHIP_STATUS.BLOCKED_BY_ME && (
              <>
                <button type="button" className="btn" onClick={handlePlayFriend}>
                  Play with Friend
                </button>
                <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.85rem', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={challengeIsRated}
                    onChange={(event) => setChallengeIsRated(event.target.checked)}
                  />
                  Rated
                </label>
              </>
            )}
          {profile.relationship_status === RELATIONSHIP_STATUS.NONE && (
            <button type="button" className="btn btn-secondary" onClick={handleAddFriend}>
              Add Friend
            </button>
          )}
          {profile.relationship_status === RELATIONSHIP_STATUS.FRIEND && (
            <button type="button" className="btn btn-secondary" onClick={handleRemoveFriend}>
              Remove Friend
            </button>
          )}
          {profile.relationship_status !== RELATIONSHIP_STATUS.BLOCKED_BY_ME && (
            <button type="button" className="btn btn-danger" onClick={handleBlock}>
              Block
            </button>
          )}
          {profile.relationship_status !== RELATIONSHIP_STATUS.NONE && (
            <span className="badge">{profile.relationship_status.replaceAll('_', ' ')}</span>
          )}
        </div>
      )}
    </div>
    <TrophyShowcase trophies={profile.trophies || []} />
    </div>
  )
}
