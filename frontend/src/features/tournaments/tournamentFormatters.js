export function formatGameTime(initialSeconds, incrementSeconds) {
  const minutes = Math.floor(initialSeconds / 60)
  return incrementSeconds > 0 ? `${minutes} + ${incrementSeconds}` : `${minutes} min`
}

export function formatDurationMinutes(minutes) {
  if (minutes < 60) {
    return `${minutes} min`
  }
  const hours = minutes / 60
  return hours === 1 ? '1 hr' : `${Number.isInteger(hours) ? hours : hours.toFixed(1)} hrs`
}

export function formatTimeLabel(isoString) {
  if (!isoString) {
    return '—'
  }
  return new Date(isoString).toLocaleTimeString([], {
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function formatDateTimeLabel(value) {
  if (!value) {
    return '—'
  }
  const dateObj = value instanceof Date ? value : new Date(value)
  if (Number.isNaN(dateObj.getTime())) {
    return '—'
  }
  return dateObj.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function resolveTournamentEndIso(tournament) {
  if (tournament?.ends_at) {
    return tournament.ends_at
  }
  return new Date(
    Date.parse(tournament.starts_at) + (tournament.duration_minutes || 60) * 60000
  ).toISOString()
}
