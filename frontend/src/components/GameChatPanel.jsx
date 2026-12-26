import { useState } from 'react'
import {
  CHAT_MESSAGE_TYPE,
  MAX_CHAT_MESSAGE_LENGTH,
  QUICK_CHAT_REACTIONS,
} from '../app/constants'
import { moderationApi } from '../services/api'

const CHAT_REPORT_REASON = 'Inappropriate in-game chat message'

export default function GameChatPanel({
  messages = [],
  currentUserId,
  disabled = false,
  onSendMessage,
}) {
  const [draft, setDraft] = useState('')
  const [reportedIds, setReportedIds] = useState({})
  const [feedbackMessage, setFeedbackMessage] = useState('')

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (disabled) {
      return
    }
    const trimmed = draft.trim()
    if (!trimmed) {
      return
    }
    setFeedbackMessage('')
    const sent = await onSendMessage(trimmed, CHAT_MESSAGE_TYPE.TEXT)
    if (sent) {
      setDraft('')
    }
  }

  const handleReaction = async (reaction) => {
    if (disabled) {
      return
    }
    setFeedbackMessage('')
    await onSendMessage(reaction, CHAT_MESSAGE_TYPE.REACTION)
  }

  const handleReportMessage = async (message) => {
    setFeedbackMessage('')
    try {
      await moderationApi.createReport({
        reported_user_id: message.sender_id,
        reason: CHAT_REPORT_REASON,
        message_content: message.content,
      })
      setReportedIds((previous) => ({ ...previous, [message.id]: true }))
      setFeedbackMessage('Message reported for moderation review.')
    } catch (error) {
      setFeedbackMessage(error.message)
    }
  }

  return (
    <div className="chat-panel">
      <h4 style={{ margin: '0 0 0.5rem 0' }}>In-Game Chat</h4>

      <div className="chat-messages">
        {messages.length === 0 ? (
          <p className="muted" style={{ margin: 0, fontSize: '0.82rem' }}>
            Say hello or send a quick reaction.
          </p>
        ) : (
          messages.map((message) => {
            const isOwnMessage = Number(message.sender_id) === Number(currentUserId)
            const isReported = Boolean(reportedIds[message.id])
            return (
              <div
                key={message.id}
                className={`chat-message ${isOwnMessage ? 'chat-message-own' : ''}`}
              >
                <div className="chat-message-meta">
                  <strong>{message.sender_username}</strong>
                  {!isOwnMessage && (
                    <button
                      type="button"
                      className="notification-link-btn"
                      disabled={isReported}
                      onClick={() => handleReportMessage(message)}
                    >
                      {isReported ? 'Reported' : 'Report'}
                    </button>
                  )}
                </div>
                <div
                  className={
                    message.message_type === CHAT_MESSAGE_TYPE.REACTION
                      ? 'chat-reaction-text'
                      : 'chat-message-body'
                  }
                >
                  {message.content}
                </div>
              </div>
            )
          })
        )}
      </div>

      {disabled ? (
        <p className="muted" style={{ margin: 0, fontSize: '0.8rem' }}>
          Chat is closed — this game has ended.
        </p>
      ) : (
        <>
          <div className="chat-reactions-bar">
            {QUICK_CHAT_REACTIONS.map((reaction) => (
              <button
                key={reaction}
                type="button"
                className="chat-reaction-btn"
                onClick={() => handleReaction(reaction)}
              >
                {reaction}
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="chat-form">
            <input
              type="text"
              maxLength={MAX_CHAT_MESSAGE_LENGTH}
              placeholder="Type a message..."
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
            />
            <button type="submit" className="btn notification-small-btn">
              Send
            </button>
          </form>
        </>
      )}

      {feedbackMessage && (
        <p className="muted" style={{ margin: '0.4rem 0 0 0', fontSize: '0.78rem' }}>
          {feedbackMessage}
        </p>
      )}
    </div>
  )
}
