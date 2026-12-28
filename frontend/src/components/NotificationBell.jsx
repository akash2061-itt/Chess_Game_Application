import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { NOTIFICATION_POLL_INTERVAL_MS, NOTIFICATION_TYPE } from '../app/constants'
import { gameRoomPath, ROUTES } from '../app/routes'
import { notificationsApi } from '../services/notificationsApi'
import { socialApi } from '../services/socialApi'

export default function NotificationBell() {
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [unreadCount, setUnreadCount] = useState(0)
  const [notifications, setNotifications] = useState([])
  const [busyId, setBusyId] = useState(null)

  const loadNotifications = useCallback(async () => {
    try {
      const data = await notificationsApi.fetchNotifications()
      setUnreadCount(data.unread_count || 0)
      setNotifications(data.notifications || [])
    } catch {
      return
    }
  }, [])

  useEffect(() => {
    loadNotifications()
    const intervalId = window.setInterval(loadNotifications, NOTIFICATION_POLL_INTERVAL_MS)
    return () => window.clearInterval(intervalId)
  }, [loadNotifications])

  const handleToggle = () => {
    const nextOpen = !open
    setOpen(nextOpen)
    if (nextOpen) {
      loadNotifications()
    }
  }

  const handleMarkRead = async (notificationId) => {
    try {
      await notificationsApi.markRead(notificationId)
      await loadNotifications()
    } catch {
      return
    }
  }

  const handleMarkAllRead = async () => {
    try {
      await notificationsApi.markAllRead()
      await loadNotifications()
    } catch {
      return
    }
  }

  const handleInvitationAction = async (notification, action) => {
    const invitationId = notification.metadata?.invitation_id
    if (!invitationId) {
      return
    }
    setBusyId(notification.id)
    try {
      const result = await socialApi.respondGameInvitation(invitationId, action)
      await notificationsApi.markRead(notification.id)
      await loadNotifications()
      if (action === 'accept' && result.game_id) {
        setOpen(false)
        navigate(gameRoomPath(result.game_id))
      }
    } finally {
      setBusyId(null)
    }
  }

  const handleFriendAction = async (notification, action) => {
    const friendshipId = notification.metadata?.friendship_id
    if (!friendshipId) {
      return
    }
    setBusyId(notification.id)
    try {
      await socialApi.respondFriendRequest(friendshipId, action)
      await notificationsApi.markRead(notification.id)
      await loadNotifications()
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="notification-wrapper">
      <button
        type="button"
        className="btn btn-secondary notification-bell-btn"
        aria-label="Notifications"
        onClick={handleToggle}
      >
        <span>Alerts</span>
        {unreadCount > 0 && <span className="notification-badge">{unreadCount}</span>}
      </button>

      {open && (
        <div className="notification-dropdown card">
          <div className="section-header" style={{ marginBottom: '0.6rem' }}>
            <strong style={{ fontSize: '0.92rem' }}>Notifications</strong>
            <div className="row-actions">
              {unreadCount > 0 && (
                <button
                  type="button"
                  className="btn btn-secondary notification-small-btn"
                  onClick={handleMarkAllRead}
                >
                  Mark all read
                </button>
              )}
              <button
                type="button"
                className="btn btn-secondary notification-small-btn"
                onClick={() => {
                  setOpen(false)
                  navigate(ROUTES.FRIENDS)
                }}
              >
                Friends
              </button>
            </div>
          </div>

          {notifications.length === 0 ? (
            <p className="muted" style={{ margin: 0, fontSize: '0.85rem' }}>
              No notifications yet.
            </p>
          ) : (
            <div className="notification-list">
              {notifications.map((item) => (
                <div
                  key={item.id}
                  className={`notification-item ${item.is_read ? '' : 'notification-item-unread'}`}
                >
                  <div className="notification-item-header">
                    <strong>{item.title}</strong>
                    {!item.is_read && (
                      <button
                        type="button"
                        className="notification-link-btn"
                        onClick={() => handleMarkRead(item.id)}
                      >
                        Read
                      </button>
                    )}
                  </div>
                  <p className="muted" style={{ margin: '0.2rem 0', fontSize: '0.82rem' }}>
                    {item.message}
                  </p>

                  {item.notification_type === NOTIFICATION_TYPE.GAME_INVITATION && !item.is_read && (
                    <div className="row-actions" style={{ marginTop: '0.35rem' }}>
                      <button
                        type="button"
                        className="btn notification-small-btn"
                        disabled={busyId === item.id}
                        onClick={() => handleInvitationAction(item, 'accept')}
                      >
                        Join
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary notification-small-btn"
                        disabled={busyId === item.id}
                        onClick={() => handleInvitationAction(item, 'decline')}
                      >
                        Decline
                      </button>
                    </div>
                  )}

                  {item.notification_type === NOTIFICATION_TYPE.FRIEND_REQUEST && !item.is_read && (
                    <div className="row-actions" style={{ marginTop: '0.35rem' }}>
                      <button
                        type="button"
                        className="btn notification-small-btn"
                        disabled={busyId === item.id}
                        onClick={() => handleFriendAction(item, 'accept')}
                      >
                        Accept
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary notification-small-btn"
                        disabled={busyId === item.id}
                        onClick={() => handleFriendAction(item, 'decline')}
                      >
                        Decline
                      </button>
                    </div>
                  )}

                  {item.notification_type === NOTIFICATION_TYPE.INVITATION_ACCEPTED &&
                    item.metadata?.game_id && (
                      <button
                        type="button"
                        className="btn notification-small-btn"
                        style={{ marginTop: '0.35rem' }}
                        onClick={() => {
                          setOpen(false)
                          navigate(gameRoomPath(item.metadata.game_id))
                        }}
                      >
                        Open Game
                      </button>
                    )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
