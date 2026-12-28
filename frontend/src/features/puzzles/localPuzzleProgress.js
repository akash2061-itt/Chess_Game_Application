const GUEST_PROGRESS_STORAGE_KEY = 'chess_guest_puzzle_progress_v1'
const GUEST_RUSH_STORAGE_KEY = 'chess_guest_rush_scores_v1'
const DAILY_GOAL = 3
const SOLVE_POINTS = 40
const DAILY_BONUS_POINTS = 60

function todayKey() {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function defaultRawProgress() {
  return {
    date: todayKey(),
    solvedIdsToday: [],
    allSolvedIds: [],
    currentStreak: 0,
    bestStreak: 0,
    attempts: [],
  }
}

function readRawProgress() {
  try {
    const raw = localStorage.getItem(GUEST_PROGRESS_STORAGE_KEY)
    if (!raw) {
      return defaultRawProgress()
    }
    const parsed = JSON.parse(raw)
    if (parsed.date !== todayKey()) {
      return {
        ...defaultRawProgress(),
        allSolvedIds: Array.isArray(parsed.allSolvedIds) ? parsed.allSolvedIds : [],
        currentStreak: Number(parsed.currentStreak) || 0,
        bestStreak: Number(parsed.bestStreak) || 0,
        attempts: Array.isArray(parsed.attempts) ? parsed.attempts.slice(0, 20) : [],
      }
    }
    return {
      date: parsed.date,
      solvedIdsToday: Array.isArray(parsed.solvedIdsToday) ? parsed.solvedIdsToday : [],
      allSolvedIds: Array.isArray(parsed.allSolvedIds) ? parsed.allSolvedIds : [],
      currentStreak: Number(parsed.currentStreak) || 0,
      bestStreak: Number(parsed.bestStreak) || 0,
      attempts: Array.isArray(parsed.attempts) ? parsed.attempts : [],
    }
  } catch {
    return defaultRawProgress()
  }
}

function toHistoryShape(raw) {
  const solvedCount = raw.allSolvedIds.length
  const dailySolvedToday = Math.min(raw.solvedIdsToday.length, DAILY_GOAL)
  const bonus = dailySolvedToday >= DAILY_GOAL ? DAILY_BONUS_POINTS : 0
  return {
    solved_count: solvedCount,
    current_streak: raw.currentStreak,
    best_streak: raw.bestStreak,
    daily_solved_today: dailySolvedToday,
    daily_goal: DAILY_GOAL,
    daily_bonus_points: DAILY_BONUS_POINTS,
    total_points: solvedCount * SOLVE_POINTS + bonus,
    attempts: raw.attempts,
  }
}

export function loadGuestPuzzleProgress() {
  return toHistoryShape(readRawProgress())
}

export function recordGuestPuzzleAttempt({ puzzle, uciMove, isCorrect }) {
  const raw = readRawProgress()
  if (isCorrect) {
    raw.currentStreak += 1
    if (raw.currentStreak > raw.bestStreak) {
      raw.bestStreak = raw.currentStreak
    }
    if (!raw.allSolvedIds.includes(puzzle.id)) {
      raw.allSolvedIds = [...raw.allSolvedIds, puzzle.id]
    }
    if (!raw.solvedIdsToday.includes(puzzle.id)) {
      raw.solvedIdsToday = [...raw.solvedIdsToday, puzzle.id]
    }
  } else {
    raw.currentStreak = 0
  }

  raw.attempts = [
    {
      id: `local-${Date.now()}`,
      puzzle_id: puzzle.id,
      puzzle_title: puzzle.title,
      difficulty: puzzle.difficulty,
      theme: puzzle.theme,
      submitted_moves: [uciMove],
      is_correct: isCorrect,
      attempted_at: new Date().toISOString(),
    },
    ...raw.attempts,
  ].slice(0, 20)

  try {
    localStorage.setItem(GUEST_PROGRESS_STORAGE_KEY, JSON.stringify(raw))
  } catch {
    return toHistoryShape(raw)
  }
  return toHistoryShape(raw)
}

function readGuestRushStore() {
  try {
    const raw = localStorage.getItem(GUEST_RUSH_STORAGE_KEY)
    return raw ? JSON.parse(raw) : {}
  } catch {
    return {}
  }
}

export function loadGuestRushScores(mode) {
  const store = readGuestRushStore()
  const entry = store[mode]
  if (!entry) {
    return { best_today: null, top_score: null }
  }
  return {
    best_today: entry.date === todayKey() ? entry.bestToday : null,
    top_score: entry.topScore ?? null,
  }
}

export function recordGuestRushScore(mode, score) {
  const store = readGuestRushStore()
  const today = todayKey()
  const current = store[mode] || { date: today, bestToday: 0, topScore: 0 }
  const nextBestToday =
    current.date === today ? Math.max(current.bestToday || 0, score) : score
  const nextTopScore = Math.max(current.topScore || 0, score)
  store[mode] = {
    date: today,
    bestToday: nextBestToday,
    topScore: nextTopScore,
  }
  try {
    localStorage.setItem(GUEST_RUSH_STORAGE_KEY, JSON.stringify(store))
  } catch {
    return { best_today: nextBestToday, top_score: nextTopScore }
  }
  return { best_today: nextBestToday, top_score: nextTopScore }
}
