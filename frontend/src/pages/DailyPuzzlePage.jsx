import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Chess } from 'chess.js'
import { PLAYER_COLOR, PUZZLE_HISTORY_DISPLAY_LIMIT } from '../app/constants'
import { ROUTES } from '../app/routes'
import ChessBoard from '../components/ChessBoard'
import PromotionModal from '../components/PromotionModal'
import PuzzleBattlePanel from '../components/PuzzleBattlePanel'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { isPromotionMove, parseFenBoard } from '../features/chess/fenUtils'
import { buildMoveArrow } from '../features/chess/moveMarkers'
import {
  loadGuestPuzzleProgress,
  loadGuestRushScores,
  recordGuestPuzzleAttempt,
  recordGuestRushScore,
} from '../features/puzzles/localPuzzleProgress'
import { puzzlesApi } from '../services/puzzlesApi'

const MODE_PUZZLES = 'puzzles'
const MODE_DAILY = 'daily'
const MODE_RUSH = 'rush'
const MODE_BATTLE = 'battle'
const MODE_CUSTOM = 'custom'

const RUSH_VARIANT_OPTIONS = [
  { key: '3MIN', icon: '⚡', label: '3 min', durationSeconds: 180 },
  { key: '5MIN', icon: '⏱', label: '5 min', durationSeconds: 300 },
  { key: 'SURVIVAL', icon: '⚔', label: 'Survival', durationSeconds: null },
]

const RUSH_MAX_STRIKES = 3
const DAILY_GOAL_DEFAULT = 3
const SPRINT_ADVANCE_DELAY_MS = 700
const SPRINT_WRONG_ADVANCE_DELAY_MS = 1200
const BATTLE_POLL_INTERVAL_MS = 1500
const REFUTATION_ARROW_COLOR = 'rgba(250, 65, 45, 0.9)'

const PUZZLE_MENU_ITEMS = [
  { key: MODE_PUZZLES, icon: '🧩', label: 'Puzzles', subtitle: 'Practice all puzzles' },
  { key: MODE_DAILY, icon: '📅', label: 'Daily Puzzle', subtitle: "Today's featured tactic" },
  { key: MODE_RUSH, icon: '🔥', label: 'Puzzle Rush', subtitle: '3m · 5m · Survival' },
  { key: MODE_BATTLE, icon: '⚔', label: 'Puzzle Battle', subtitle: 'Online 1v1 · 3 strikes' },
  { key: MODE_CUSTOM, icon: '🎯', label: 'Custom Puzzles', subtitle: 'Filter by theme & level' },
]

function formatTimer(seconds) {
  if (seconds === null || seconds === undefined) {
    return '∞'
  }
  const safe = Math.max(0, seconds)
  const mins = Math.floor(safe / 60)
  const secs = safe % 60
  return `${mins}:${String(secs).padStart(2, '0')}`
}

function shufflePuzzles(puzzles, avoidFirstId = null) {
  const copy = [...puzzles]
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[copy[i], copy[j]] = [copy[j], copy[i]]
  }
  if (avoidFirstId !== null && copy.length > 1 && copy[0].id === avoidFirstId) {
    const swapIdx = 1 + Math.floor(Math.random() * (copy.length - 1))
    ;[copy[0], copy[swapIdx]] = [copy[swapIdx], copy[0]]
  }
  return copy
}

export default function DailyPuzzlePage() {
  const { user } = useAuth()
  const [mode, setMode] = useState(MODE_DAILY)
  const [dailyPuzzle, setDailyPuzzle] = useState(null)
  const [allPuzzles, setAllPuzzles] = useState([])
  const [sprintQueue, setSprintQueue] = useState([])
  const [puzzleIndex, setPuzzleIndex] = useState(0)
  const [puzzleStepKey, setPuzzleStepKey] = useState(0)
  const [difficultyFilter, setDifficultyFilter] = useState('')
  const [themeFilter, setThemeFilter] = useState('')
  const [attemptResult, setAttemptResult] = useState(null)
  const [showHint, setShowHint] = useState(false)
  const [showMilestoneBanner, setShowMilestoneBanner] = useState(false)
  const { boardTheme } = useTheme()
  const [pendingPromotion, setPendingPromotion] = useState(null)
  const [displayFen, setDisplayFen] = useState('')
  const [lastMoveUci, setLastMoveUci] = useState('')
  const [moveSequence, setMoveSequence] = useState([])
  const [activeLegalMoves, setActiveLegalMoves] = useState([])
  const [battle, setBattle] = useState(null)
  const [battleBusy, setBattleBusy] = useState(false)
  const [battleWaitSeconds, setBattleWaitSeconds] = useState(0)
  const [activeTurnOverride, setActiveTurnOverride] = useState(null)
  const [elapsedSeconds, setElapsedSeconds] = useState(0)
  const [isTransitioning, setIsTransitioning] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [history, setHistory] = useState({
    solved_count: 0,
    current_streak: 0,
    best_streak: 0,
    daily_solved_today: 0,
    daily_goal: DAILY_GOAL_DEFAULT,
    daily_bonus_points: 60,
    total_points: 0,
    attempts: [],
  })
  const [errorMessage, setErrorMessage] = useState('')

  const [rushVariant, setRushVariant] = useState('5MIN')
  const [rushTab, setRushTab] = useState('play')
  const [rushSummary, setRushSummary] = useState({
    mode: '5MIN',
    best_today: null,
    top_score: null,
    leaderboard: [],
  })

  const [sprintActive, setSprintActive] = useState(false)
  const [sprintSecondsLeft, setSprintSecondsLeft] = useState(300)
  const [sprintScore, setSprintScore] = useState(0)
  const [sprintStrikes, setSprintStrikes] = useState(0)
  const [sprintFinished, setSprintFinished] = useState(false)
  const advanceTimerRef = useRef(null)
  const savedRunRef = useRef(false)
  const lastPuzzleIdRef = useRef(null)

  const activeRushOption = useMemo(
    () => RUSH_VARIANT_OPTIONS.find((item) => item.key === rushVariant) || RUSH_VARIANT_OPTIONS[1],
    [rushVariant]
  )

  const clearPendingAdvance = () => {
    if (advanceTimerRef.current) {
      window.clearTimeout(advanceTimerRef.current)
      advanceTimerRef.current = null
    }
  }

  const loadRushSummary = useCallback(async (selectedVariant) => {
    try {
      const data = await puzzlesApi.fetchRushSummary(selectedVariant)
      if (!user) {
        const localScores = loadGuestRushScores(selectedVariant)
        setRushSummary({
          ...data,
          best_today: localScores.best_today,
          top_score: localScores.top_score,
        })
        return
      }
      setRushSummary(data)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }, [user])

  const loadData = useCallback(async () => {
    try {
      const [daily, bank] = await Promise.all([
        puzzlesApi.fetchDailyPuzzle(),
        puzzlesApi.fetchPuzzles(),
      ])
      setDailyPuzzle(daily)
      const isProcedural = (item) =>
        item.required_move_count === 1 &&
        /^(Back Rank Strike|Smothered Finish|Arabian Mate|Rook Ladder|Queen Corner Mate|Rook Opposition Mate|Lolli Attack) \(/.test(
          item.title
        )
      const realUnsolved = shufflePuzzles(bank.filter((item) => !isProcedural(item) && !item.solved_by_me))
      const realSolved = shufflePuzzles(bank.filter((item) => !isProcedural(item) && item.solved_by_me))
      const otherUnsolved = shufflePuzzles(bank.filter((item) => isProcedural(item) && !item.solved_by_me))
      const otherSolved = shufflePuzzles(bank.filter((item) => isProcedural(item) && item.solved_by_me))
      setAllPuzzles([...realUnsolved, ...realSolved, ...otherUnsolved, ...otherSolved])
      setDisplayFen(daily.fen)
      if (user) {
        const puzzleHistory = await puzzlesApi.fetchHistory()
        setHistory(puzzleHistory)
      } else {
        setHistory(loadGuestPuzzleProgress())
      }
    } catch (error) {
      setErrorMessage(error.message)
    }
  }, [user])

  useEffect(() => {
    loadData()
    return () => clearPendingAdvance()
  }, [loadData])

  useEffect(() => {
    if (mode === MODE_RUSH) {
      loadRushSummary(rushVariant)
    }
  }, [mode, rushVariant, loadRushSummary])

  const finishSprintRun = useCallback(
    async (finalScore, finalStrikes) => {
      clearPendingAdvance()
      setIsTransitioning(false)
      setSprintActive(false)
      setSprintFinished(true)
      if (mode === MODE_RUSH && !savedRunRef.current) {
        savedRunRef.current = true
        if (user) {
          try {
            const updated = await puzzlesApi.recordRushRun({
              mode: rushVariant,
              score: finalScore,
              strikes: finalStrikes,
            })
            setRushSummary(updated)
          } catch (error) {
            setErrorMessage(error.message)
          }
        } else {
          const localScores = recordGuestRushScore(rushVariant, finalScore)
          setRushSummary((previous) => ({
            ...previous,
            best_today: localScores.best_today,
            top_score: localScores.top_score,
          }))
        }
      }
    },
    [mode, user, rushVariant]
  )

  useEffect(() => {
    if (!sprintActive || sprintFinished) {
      return undefined
    }
    if (mode === MODE_RUSH && activeRushOption.durationSeconds === null) {
      return undefined
    }
    const intervalId = window.setInterval(() => {
      setSprintSecondsLeft((previous) => {
        if (previous <= 1) {
          finishSprintRun(sprintScore, sprintStrikes)
          return 0
        }
        return previous - 1
      })
    }, 1000)
    return () => window.clearInterval(intervalId)
  }, [sprintActive, sprintFinished, mode, activeRushOption, finishSprintRun, sprintScore, sprintStrikes])

  const themeOptions = useMemo(
    () => Array.from(new Set(allPuzzles.map((item) => item.theme))).sort(),
    [allPuzzles]
  )

  const filteredPuzzles = useMemo(() => {
    return allPuzzles.filter((item) => {
      if (difficultyFilter && item.difficulty !== difficultyFilter) {
        return false
      }
      if (themeFilter && item.theme !== themeFilter) {
        return false
      }
      return true
    })
  }, [allPuzzles, difficultyFilter, themeFilter])

  useEffect(() => {
    if (mode !== MODE_BATTLE || !battle || !user) {
      return undefined
    }
    if (battle.status !== 'WAITING' && battle.status !== 'ACTIVE') {
      return undefined
    }
    const intervalId = window.setInterval(async () => {
      try {
        const nextBattle = await puzzlesApi.fetchBattle(battle.id)
        setBattle((previous) => {
          if (
            previous &&
            nextBattle.status === 'ACTIVE' &&
            previous.status === 'WAITING'
          ) {
            setAttemptResult(null)
            setPuzzleStepKey((k) => k + 1)
          }
          return nextBattle
        })
      } catch {
        return
      }
    }, BATTLE_POLL_INTERVAL_MS)
    return () => window.clearInterval(intervalId)
  }, [mode, battle?.id, battle?.status, user])

  useEffect(() => {
    if (mode !== MODE_BATTLE || battle?.status !== 'WAITING') {
      setBattleWaitSeconds(0)
      return undefined
    }
    const timerId = window.setInterval(() => {
      setBattleWaitSeconds((previous) => previous + 1)
    }, 1000)
    return () => window.clearInterval(timerId)
  }, [mode, battle?.status])

  const isSprintMode = mode === MODE_RUSH

  const activePuzzle = useMemo(() => {
    if (mode === MODE_BATTLE) {
      if (battle?.status === 'ACTIVE' && battle.current_puzzle) {
        return battle.current_puzzle
      }
      return null
    }
    if (mode === MODE_DAILY) {
      return dailyPuzzle
    }
    if (isSprintMode) {
      if (sprintQueue.length === 0) {
        return allPuzzles[0] || null
      }
      return sprintQueue[puzzleIndex % sprintQueue.length]
    }
    const pool = mode === MODE_CUSTOM ? filteredPuzzles : allPuzzles
    if (pool.length === 0) {
      return null
    }
    return pool[puzzleIndex % pool.length]
  }, [mode, battle, isSprintMode, dailyPuzzle, sprintQueue, filteredPuzzles, allPuzzles, puzzleIndex])

  useEffect(() => {
    if (activePuzzle) {
      lastPuzzleIdRef.current = activePuzzle.id
      setDisplayFen(activePuzzle.fen)
      setActiveLegalMoves(activePuzzle.legal_moves || [])
      setActiveTurnOverride(null)
      setMoveSequence([])
      setAttemptResult(null)
      setLastMoveUci('')
      setShowHint(false)
      setElapsedSeconds(0)
      setIsTransitioning(false)
    }
  }, [activePuzzle?.id, puzzleStepKey, mode])

  useEffect(() => {
    if (!activePuzzle || attemptResult?.correct || isSprintMode) {
      return undefined
    }
    const intervalId = window.setInterval(() => {
      setElapsedSeconds((previous) => previous + 1)
    }, 1000)
    return () => window.clearInterval(intervalId)
  }, [activePuzzle, attemptResult?.correct, isSprintMode])

  const board = useMemo(
    () => (activePuzzle ? parseFenBoard(displayFen || activePuzzle.fen) : null),
    [activePuzzle, displayFen]
  )

  const handleGenerateFresh = async () => {
    if (isGenerating) {
      return
    }
    setIsGenerating(true)
    setErrorMessage('')
    try {
      const created = await puzzlesApi.generatePuzzles({
        count: 10,
        difficulty: mode === MODE_CUSTOM ? difficultyFilter : '',
        theme: mode === MODE_CUSTOM ? themeFilter : '',
      })
      if (created.length === 0) {
        setErrorMessage('No additional unique puzzles could be generated for this filter.')
        return
      }
      setAllPuzzles((previous) => [...created, ...previous])
      setPuzzleIndex(0)
      setPuzzleStepKey((k) => k + 1)
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsGenerating(false)
    }
  }

  const advanceSprintQueue = () => {
    setPuzzleIndex((previous) => {
      const nextIdx = previous + 1
      if (sprintQueue.length > 0 && nextIdx % sprintQueue.length === 0) {
        puzzlesApi
          .generatePuzzles({ count: 10 })
          .then((freshBatch) => {
            if (freshBatch.length > 0) {
              setAllPuzzles((prev) => [...freshBatch, ...prev])
              setSprintQueue(shufflePuzzles(freshBatch, lastPuzzleIdRef.current))
            } else {
              setSprintQueue((currentQueue) => shufflePuzzles(currentQueue, lastPuzzleIdRef.current))
            }
          })
          .catch(() => {
            setSprintQueue((currentQueue) => shufflePuzzles(currentQueue, lastPuzzleIdRef.current))
          })
        setPuzzleStepKey((k) => k + 1)
        return 0
      }
      setPuzzleStepKey((k) => k + 1)
      return nextIdx
    })
  }

  const startSprint = () => {
    clearPendingAdvance()
    savedRunRef.current = false
    const freshQueue = shufflePuzzles(allPuzzles, lastPuzzleIdRef.current)
    setSprintQueue(freshQueue)
    setPuzzleIndex(0)
    setPuzzleStepKey((k) => k + 1)
    setSprintSecondsLeft(activeRushOption.durationSeconds)
    setSprintScore(0)
    setSprintStrikes(0)
    setSprintFinished(false)
    setSprintActive(true)
    setAttemptResult(null)
    setErrorMessage('')
    setRushTab('play')
  }

  const handleModeChange = (nextMode) => {
    clearPendingAdvance()
    setMode(nextMode)
    setErrorMessage('')
    setAttemptResult(null)
    setShowMilestoneBanner(false)
    setSprintActive(false)
    setSprintFinished(false)
    setSprintScore(0)
    setSprintStrikes(0)
    setIsTransitioning(false)
    if (nextMode === MODE_PUZZLES && allPuzzles.length > 0) {
      const unsolved = shufflePuzzles(allPuzzles.filter((item) => !item.solved_by_me), lastPuzzleIdRef.current)
      const solved = shufflePuzzles(allPuzzles.filter((item) => item.solved_by_me), lastPuzzleIdRef.current)
      setAllPuzzles([...unsolved, ...solved])
    }
    setPuzzleIndex(0)
    setPuzzleStepKey((k) => k + 1)
  }

  const handleNextPuzzle = () => {
    clearPendingAdvance()
    setShowMilestoneBanner(false)
    if (mode === MODE_DAILY) {
      const currentId = dailyPuzzle?.id
      const currentPos = allPuzzles.findIndex((item) => item.id === currentId)
      const nextIdx =
        allPuzzles.length > 1
          ? (currentPos + 1) % allPuzzles.length
          : 0
      setMode(MODE_PUZZLES)
      setPuzzleIndex(nextIdx)
      setPuzzleStepKey((k) => k + 1)
      return
    }
    if (isSprintMode && sprintActive) {
      advanceSprintQueue()
      return
    }
    setPuzzleIndex((previous) => previous + 1)
    setPuzzleStepKey((k) => k + 1)
  }

  const applyMoveToDisplayFen = (fen, fromSquare, toSquare, promotion) => {
    try {
      const chessInstance = new Chess(fen)
      const played = chessInstance.move({
        from: fromSquare,
        to: toSquare,
        promotion: promotion || undefined,
      })
      if (played) {
        setDisplayFen(chessInstance.fen())
      }
    } catch {
      return
    }
  }

  const handleJoinBattleQueue = async () => {
    if (!user || battleBusy) {
      return
    }
    setBattleBusy(true)
    setErrorMessage('')
    setAttemptResult(null)
    try {
      const nextBattle = await puzzlesApi.joinBattleQueue()
      setBattle(nextBattle)
      setPuzzleStepKey((k) => k + 1)
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setBattleBusy(false)
    }
  }

  const handleLeaveBattleQueue = async () => {
    if (!user || battleBusy) {
      return
    }
    setBattleBusy(true)
    setErrorMessage('')
    try {
      await puzzlesApi.leaveBattleQueue()
      setBattle(null)
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setBattleBusy(false)
    }
  }

  const handleResignBattle = async () => {
    if (!user || !battle || battleBusy) {
      return
    }
    setBattleBusy(true)
    setErrorMessage('')
    try {
      const updated = await puzzlesApi.resignBattle(battle.id)
      setBattle(updated)
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setBattleBusy(false)
    }
  }

  const submitMove = async (fromSquare, toSquare, promotion = '') => {
    if (!activePuzzle || isTransitioning || isDailyLimitLocked) {
      return
    }
    const uciMove = `${fromSquare}${toSquare}${promotion}`
    const candidateSequence = [...moveSequence, uciMove]
    setLastMoveUci(uciMove)
    setErrorMessage('')
    try {
      if (mode === MODE_BATTLE) {
        if (!battle || battle.status !== 'ACTIVE' || battle.you?.finished) {
          return
        }
        const response = await puzzlesApi.submitBattleMove(
          battle.id,
          candidateSequence.length > 1 ? candidateSequence : uciMove
        )
        const result = response.attempt
        setAttemptResult(result)
        if (result.status === 'CONTINUE') {
          applyMoveToDisplayFen(displayFen || activePuzzle.fen, fromSquare, toSquare, promotion)
          const nextSequence = result.opponent_best_move_uci
            ? [...candidateSequence, result.opponent_best_move_uci]
            : candidateSequence
          setMoveSequence(nextSequence)
          setIsTransitioning(true)
          advanceTimerRef.current = window.setTimeout(() => {
            if (result.next_fen) {
              setDisplayFen(result.next_fen)
            }
            if (result.opponent_best_move_uci) {
              setLastMoveUci(result.opponent_best_move_uci)
            }
            if (Array.isArray(result.next_legal_moves)) {
              setActiveLegalMoves(result.next_legal_moves)
            }
            if (result.next_turn) {
              setActiveTurnOverride(result.next_turn)
            }
            setIsTransitioning(false)
          }, 480)
          return
        }
        if (result.move_san || result.correct) {
          applyMoveToDisplayFen(displayFen || activePuzzle.fen, fromSquare, toSquare, promotion)
        }
        const delayMs = result.correct ? SPRINT_ADVANCE_DELAY_MS : SPRINT_WRONG_ADVANCE_DELAY_MS
        setIsTransitioning(true)
        advanceTimerRef.current = window.setTimeout(() => {
          setBattle(response.battle)
          setAttemptResult(null)
          setMoveSequence([])
          setPuzzleStepKey((k) => k + 1)
          setIsTransitioning(false)
        }, delayMs)
        return
      }

      const result = await puzzlesApi.submitAttempt(
        activePuzzle.id,
        candidateSequence.length > 1 ? candidateSequence : uciMove,
        { isDaily: mode === MODE_DAILY }
      )
      setAttemptResult(result)
      if (result.status === 'LIMIT_REACHED') {
        return
      }
      const previousDailyCount = history.daily_solved_today || 0

      if (result.status === 'CONTINUE') {
        applyMoveToDisplayFen(displayFen || activePuzzle.fen, fromSquare, toSquare, promotion)
        const nextSequence = result.opponent_best_move_uci
          ? [...candidateSequence, result.opponent_best_move_uci]
          : candidateSequence
        setMoveSequence(nextSequence)
        setIsTransitioning(true)
        advanceTimerRef.current = window.setTimeout(() => {
          if (result.next_fen) {
            setDisplayFen(result.next_fen)
          }
          if (result.opponent_best_move_uci) {
            setLastMoveUci(result.opponent_best_move_uci)
          }
          if (Array.isArray(result.next_legal_moves)) {
            setActiveLegalMoves(result.next_legal_moves)
          }
          if (result.next_turn) {
            setActiveTurnOverride(result.next_turn)
          }
          setIsTransitioning(false)
        }, 480)
        return
      }

      if (result.move_san || result.correct) {
        applyMoveToDisplayFen(displayFen || activePuzzle.fen, fromSquare, toSquare, promotion)
      }

      if (result.correct) {
        setAllPuzzles((previous) =>
          previous.map((item) =>
            item.id === activePuzzle.id ? { ...item, solved_by_me: true } : item
          )
        )
        if (mode === MODE_DAILY) {
          setDailyPuzzle((previous) => (previous ? { ...previous, solved_by_me: true } : previous))
        }
        if (isSprintMode && sprintActive) {
          const nextScore = sprintScore + 1
          setSprintScore(nextScore)
          setIsTransitioning(true)
          advanceTimerRef.current = window.setTimeout(() => {
            advanceSprintQueue()
          }, SPRINT_ADVANCE_DELAY_MS)
        }
      } else if (isSprintMode && sprintActive && result.move_san) {
        const nextStrikes = sprintStrikes + 1
        setSprintStrikes(nextStrikes)
        setIsTransitioning(true)
        if (nextStrikes >= RUSH_MAX_STRIKES) {
          advanceTimerRef.current = window.setTimeout(() => {
            finishSprintRun(sprintScore, nextStrikes)
          }, SPRINT_WRONG_ADVANCE_DELAY_MS)
        } else {
          advanceTimerRef.current = window.setTimeout(() => {
            advanceSprintQueue()
          }, SPRINT_WRONG_ADVANCE_DELAY_MS)
        }
      }

      let updatedHistory = null
      if (user) {
        updatedHistory = await puzzlesApi.fetchHistory()
      } else if (result.move_san || result.correct) {
        updatedHistory = recordGuestPuzzleAttempt({
          puzzle: activePuzzle,
          uciMove,
          isCorrect: Boolean(result.correct),
        })
      }
      if (updatedHistory) {
        setHistory(updatedHistory)
        if (
          !isSprintMode &&
          result.correct &&
          previousDailyCount < updatedHistory.daily_goal &&
          updatedHistory.daily_solved_today >= updatedHistory.daily_goal
        ) {
          setShowMilestoneBanner(true)
        }
      }
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleMoveAttempt = (fromSquare, toSquare) => {
    if (!activePuzzle || !board || isTransitioning) {
      return
    }
    if (isSprintMode && !sprintActive) {
      return
    }
    if (isPromotionMove(board, fromSquare, toSquare)) {
      setPendingPromotion({ fromSquare, toSquare })
      return
    }
    submitMove(fromSquare, toSquare)
  }

  const currentMenu = PUZZLE_MENU_ITEMS.find((item) => item.key === mode) || PUZZLE_MENU_ITEMS[1]
  const refutationArrows = useMemo(() => {
    if (
      !attemptResult ||
      attemptResult.correct ||
      attemptResult.status === 'CONTINUE' ||
      !attemptResult.opponent_best_move_uci
    ) {
      return []
    }
    const arrow = buildMoveArrow(attemptResult.opponent_best_move_uci, REFUTATION_ARROW_COLOR)
    return arrow ? [arrow] : []
  }, [attemptResult])
  const dailyGoalValue = history.daily_goal || DAILY_GOAL_DEFAULT
  const isDailyLimitLocked =
    mode === MODE_DAILY && (history.daily_solved_today || 0) >= dailyGoalValue
  const currentTurn = activeTurnOverride || activePuzzle?.turn || PLAYER_COLOR.WHITE
  const boardInteractive =
    Boolean(activePuzzle) &&
    !isTransitioning &&
    !isDailyLimitLocked &&
    !attemptResult?.correct &&
    (attemptResult?.status === 'CONTINUE' || !attemptResult?.opponent_best_move_uci) &&
    (!isSprintMode || (sprintActive && !sprintFinished)) &&
    (mode !== MODE_BATTLE || (battle?.status === 'ACTIVE' && !battle?.you?.finished))
  const coachText = isDailyLimitLocked
    ? `Daily limit reached (${dailyGoalValue}/${dailyGoalValue})! Come back tomorrow, or switch to Puzzles / Puzzle Rush to keep training.`
    : attemptResult?.coach_message ||
      attemptResult?.message ||
      activePuzzle?.coach_intro ||
      'Find the strongest move on the board.'
  const dailyProgressPct = Math.min(
    100,
    Math.round(((history.daily_solved_today || 0) / dailyGoalValue) * 100)
  )

  return (
    <div className="puzzle-hub-layout">
      <aside className="card puzzle-mode-menu">
        <div className="puzzle-mode-menu-title">Puzzles</div>
        {PUZZLE_MENU_ITEMS.map((item) => (
          <button
            key={item.key}
            type="button"
            className={`puzzle-mode-btn ${mode === item.key ? 'puzzle-mode-active' : ''}`}
            onClick={() => handleModeChange(item.key)}
          >
            <span className="puzzle-mode-icon">{item.icon}</span>
            <span className="puzzle-mode-text">
              <strong>{item.label}</strong>
              <span className="muted">{item.subtitle}</span>
            </span>
          </button>
        ))}
      </aside>

      <div className="game-layout puzzle-main-area">
        <div className="board-column" style={{ position: 'relative' }}>
          {!activePuzzle ? (
            <div className="card">
              {mode === MODE_BATTLE ? (
                <div style={{ textAlign: 'center', padding: '2rem 1rem' }}>
                  <div style={{ fontSize: '2.5rem', marginBottom: '0.5rem' }}>⚔</div>
                  <h3 style={{ margin: '0 0 0.4rem' }}>
                    {battle?.status === 'WAITING'
                      ? 'Waiting for an online opponent...'
                      : battle?.status === 'COMPLETED'
                        ? 'Battle Finished'
                        : 'Online 1v1 Puzzle Battle'}
                  </h3>
                  <p className="muted" style={{ margin: 0 }}>
                    {battle?.status === 'WAITING'
                      ? 'As soon as another player joins the queue, both boards start together on the same puzzles.'
                      : battle?.status === 'COMPLETED'
                        ? 'Check your final score on the right or queue up for another live battle.'
                        : 'Matches two online players on the same puzzle queue. 3-minute clock · 3 strikes.'}
                  </p>
                </div>
              ) : errorMessage ? (
                <div className="alert-error">{errorMessage}</div>
              ) : (
                <p className="muted" style={{ margin: 0 }}>
                  {mode === MODE_CUSTOM
                    ? 'No puzzles match the selected difficulty and theme.'
                    : 'Loading puzzles...'}
                </p>
              )}
            </div>
          ) : (
            <>
              <div className="player-bar">
                <strong>{activePuzzle.title}</strong>
                <span className="badge">{activePuzzle.difficulty}</span>
              </div>
              <div className="puzzle-board-wrap">
                <ChessBoard
                  fen={displayFen || activePuzzle.fen}
                  legalMoves={boardInteractive ? activeLegalMoves : []}
                  lastMoveUci={lastMoveUci}
                  arrows={refutationArrows}
                  turn={currentTurn}
                  flipped={activePuzzle.turn === PLAYER_COLOR.BLACK}
                  interactive={boardInteractive}
                  allowedColor={activePuzzle.turn}
                  boardTheme={boardTheme}
                  onMoveAttempt={handleMoveAttempt}
                />
                {showMilestoneBanner && (
                  <div
                    className="puzzle-milestone-overlay"
                    onClick={() => setShowMilestoneBanner(false)}
                    role="presentation"
                  >
                    <div className="puzzle-milestone-pieces">
                      {[1, 2, 3].map((step) => (
                        <div key={step} className="puzzle-milestone-piece">
                          <span className="puzzle-milestone-check">✓</span>
                          <strong>{step}</strong>
                        </div>
                      ))}
                    </div>
                    <h3 style={{ margin: '0.6rem 0 0.15rem' }}>Daily Solver</h3>
                    <span className="muted">
                      Reward: {history.daily_bonus_points} points
                    </span>
                  </div>
                )}
              </div>
            </>
          )}
        </div>

        <div className="side-column">
          {mode === MODE_BATTLE ? (
            <PuzzleBattlePanel
              user={user}
              battle={battle}
              battleWaitSeconds={battleWaitSeconds}
              isBusy={battleBusy}
              attemptResult={attemptResult}
              coachText={coachText}
              errorMessage={errorMessage}
              onJoinQueue={handleJoinBattleQueue}
              onLeaveQueue={handleLeaveBattleQueue}
              onResign={handleResignBattle}
            />
          ) : mode === MODE_RUSH && !sprintActive ? (
            <div className="card rush-panel">
              <div className="rush-header">
                <span style={{ fontSize: '1.6rem' }}>🔥</span>
                <h2>Puzzle Rush</h2>
              </div>

              {!user && (
                <div className="tourn-rules-box" style={{ textAlign: 'center' }}>
                  Progress is saved on this device. <Link to={ROUTES.AUTH}>Sign in</Link> to sync to your account and join the leaderboard.
                </div>
              )}

              {errorMessage && <div className="alert-error" style={{ marginBottom: 0 }}>{errorMessage}</div>}

              <div className="rush-stats-row">
                <div className="rush-stat-card">
                  <div className="rush-stat-value">
                    <span>📅</span>
                    <strong>{rushSummary.best_today ?? '--'}</strong>
                  </div>
                  <span className="rush-stat-label">Best Today</span>
                </div>
                <div className="rush-stat-card">
                  <div className="rush-stat-value">
                    <span>📊</span>
                    <strong>{rushSummary.top_score ?? '--'}</strong>
                  </div>
                  <span className="rush-stat-label">Top Score</span>
                </div>
              </div>

              <div className="rush-tabs">
                <button
                  type="button"
                  className={`tourn-lobby-tab ${rushTab === 'play' ? 'tourn-lobby-tab-active' : ''}`}
                  onClick={() => setRushTab('play')}
                >
                  Play
                </button>
                <button
                  type="button"
                  className={`tourn-lobby-tab ${rushTab === 'leaderboard' ? 'tourn-lobby-tab-active' : ''}`}
                  onClick={() => setRushTab('leaderboard')}
                >
                  Leaderboard
                </button>
              </div>

              {rushTab === 'play' ? (
                <>
                  {sprintFinished && (
                    <div className="alert-success" style={{ marginBottom: 0 }}>
                      Run finished! Score: <strong>{sprintScore}</strong> · Strikes: {sprintStrikes}/{RUSH_MAX_STRIKES}
                    </div>
                  )}
                  <div className="rush-variant-list">
                    {RUSH_VARIANT_OPTIONS.map((option) => (
                      <button
                        key={option.key}
                        type="button"
                        className={`rush-variant-btn ${
                          rushVariant === option.key ? 'rush-variant-active' : ''
                        }`}
                        onClick={() => setRushVariant(option.key)}
                      >
                        <span>{option.icon}</span>
                        <strong>{option.label}</strong>
                      </button>
                    ))}
                  </div>
                  <button
                    type="button"
                    className="btn tourn-cta-btn"
                    disabled={allPuzzles.length === 0}
                    onClick={startSprint}
                  >
                    {sprintFinished ? 'Play Again' : 'Play'}
                  </button>
                </>
              ) : (
                <div className="rush-leaderboard">
                  {rushSummary.leaderboard.length === 0 ? (
                    <p className="muted" style={{ textAlign: 'center', margin: '1rem 0' }}>
                      No {activeRushOption.label} runs yet. Be the first!
                    </p>
                  ) : (
                    rushSummary.leaderboard.map((entry) => (
                      <div key={entry.player_id} className="tourn-standing-row">
                        <div className="tourn-standing-left">
                          <span className="muted" style={{ width: '24px' }}>#{entry.rank}</span>
                          <strong>{entry.username}</strong>
                        </div>
                        <strong>{entry.score}</strong>
                      </div>
                    ))
                  )}
                </div>
              )}

              {(mode === MODE_PUZZLES || mode === MODE_CUSTOM) && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={isGenerating}
                  onClick={handleGenerateFresh}
                >
                  {isGenerating ? 'Fetching...' : '+ Fetch New Puzzles'}
                </button>
              )}
            </div>
          ) : (
            <div className="card puzzle-side-panel">
              <div className="section-header" style={{ marginBottom: '0.5rem' }}>
                <h3 style={{ margin: 0, display: 'inline-flex', alignItems: 'center', gap: '0.45rem' }}>
                  <span className="puzzle-streak-badge">{history.current_streak}</span>
                  <span>{currentMenu.label}</span>
                </h3>
                {mode === MODE_DAILY ? (
                  <span className={`badge ${isDailyLimitLocked ? 'badge-suspended' : 'badge-active'}`}>
                    {history.daily_solved_today || 0}/{dailyGoalValue} Today
                  </span>
                ) : activePuzzle?.solved_by_me && !isSprintMode ? (
                  <span className="badge badge-active">SOLVED</span>
                ) : null}
              </div>

              {!user && (
                <div className="tourn-rules-box" style={{ textAlign: 'center' }}>
                  Progress is saved on this device. <Link to={ROUTES.AUTH}>Sign in</Link> to sync streaks to your account.
                </div>
              )}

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
                    {isDailyLimitLocked
                      ? 'Daily Limit Reached'
                      : attemptResult
                        ? attemptResult.correct
                          ? '✓ Solved'
                          : attemptResult.status === 'CONTINUE'
                            ? '✓ Good move'
                            : '✕ Not quite'
                        : 'Coach'}
                  </div>
                  <div>{coachText}</div>
                </div>
              </div>

              {!isSprintMode && (
                <div className="puzzle-progress-block">
                  <div className="puzzle-points-row">
                    <strong>{history.total_points.toLocaleString()}</strong>
                    {attemptResult?.points_earned > 0 && (
                      <span className="gameover-delta-positive">
                        +{attemptResult.points_earned}
                      </span>
                    )}
                    <span className="puzzle-flame-streak">🔥 {history.current_streak}</span>
                    <span className="muted" style={{ marginLeft: 'auto', fontSize: '0.78rem' }}>
                      Best: {history.best_streak}
                    </span>
                  </div>
                  <div className="puzzle-daily-bar-wrap">
                    <div className="puzzle-daily-bar-track">
                      <div
                        className="puzzle-daily-bar-fill"
                        style={{ width: `${dailyProgressPct}%` }}
                      />
                    </div>
                    <span className="puzzle-daily-goal-badge">
                      {history.daily_solved_today}/{history.daily_goal}
                    </span>
                  </div>
                </div>
              )}

              {mode === MODE_CUSTOM && (
                <div className="row-actions" style={{ marginBottom: '0.65rem' }}>
                  <select
                    value={difficultyFilter}
                    onChange={(event) => {
                      setDifficultyFilter(event.target.value)
                      setPuzzleIndex(0)
                      setPuzzleStepKey((k) => k + 1)
                    }}
                    style={{ flex: 1 }}
                  >
                    <option value="">All Levels</option>
                    <option value="BEGINNER">Beginner</option>
                    <option value="INTERMEDIATE">Intermediate</option>
                    <option value="ADVANCED">Advanced</option>
                  </select>
                  <select
                    value={themeFilter}
                    onChange={(event) => {
                      setThemeFilter(event.target.value)
                      setPuzzleIndex(0)
                      setPuzzleStepKey((k) => k + 1)
                    }}
                    style={{ flex: 1 }}
                  >
                    <option value="">All Themes</option>
                    {themeOptions.map((theme) => (
                      <option key={theme} value={theme}>
                        {theme}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {isSprintMode && (
                <div className="puzzle-sprint-bar">
                  <div className="puzzle-sprint-stat">
                    <span className="muted">Time</span>
                    <strong>{formatTimer(sprintSecondsLeft)}</strong>
                  </div>
                  <div className="puzzle-sprint-stat">
                    <span className="muted">Score</span>
                    <strong style={{ color: 'var(--accent)' }}>
                      {sprintScore}
                    </strong>
                  </div>
                  <div className="puzzle-sprint-stat">
                    <span className="muted">Strikes</span>
                    <strong style={{ color: sprintStrikes > 0 ? 'var(--danger)' : 'var(--muted)' }}>
                      {Array.from({ length: RUSH_MAX_STRIKES })
                        .map((_, idx) => (idx < sprintStrikes ? '✕' : '○'))
                        .join(' ')}
                    </strong>
                  </div>
                </div>
              )}

              {errorMessage && <div className="alert-error">{errorMessage}</div>}

              {sprintFinished && (
                <div className="alert-error">
                  Run Over — Final Score: {sprintScore}
                </div>
              )}

              {showHint && activePuzzle && (
                <div className="tourn-rules-box">
                  <strong>Hint:</strong> {activePuzzle.hint}
                </div>
              )}

              {!isSprintMode && (
                <div className="puzzle-meta-line">
                  <span className="muted">{activePuzzle?.theme}</span>
                  <span className="muted">⏱ {formatTimer(elapsedSeconds)}</span>
                </div>
              )}

              {isSprintMode && !sprintActive ? (
                <button
                  type="button"
                  className="btn battle-full-btn"
                  disabled={allPuzzles.length === 0}
                  onClick={startSprint}
                >
                  {sprintFinished ? 'Play Again' : `Start ${currentMenu.label}`}
                </button>
              ) : (
                <div className="puzzle-action-bar">
                  <button
                    type="button"
                    className={`btn ${
                      attemptResult && !attemptResult.correct && attemptResult.opponent_best_move_uci
                        ? ''
                        : 'btn-secondary'
                    }`}
                    title="Try Again"
                    onClick={() => {
                      if (!activePuzzle) {
                        return
                      }
                      clearPendingAdvance()
                      setIsTransitioning(false)
                      setAttemptResult(null)
                      setMoveSequence([])
                      setActiveLegalMoves(activePuzzle.legal_moves || [])
                      setActiveTurnOverride(null)
                      setDisplayFen(activePuzzle.fen)
                      setLastMoveUci('')
                      setShowMilestoneBanner(false)
                    }}
                  >
                    ↺
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    title="Show Hint"
                    onClick={() => setShowHint((visible) => !visible)}
                  >
                    🔍
                  </button>
                  <button
                    type="button"
                    className="btn puzzle-next-btn"
                    onClick={handleNextPuzzle}
                    title={isDailyLimitLocked ? 'Play Unlimited Puzzles' : 'Next Puzzle'}
                  >
                    {mode === MODE_DAILY
                      ? isDailyLimitLocked
                        ? 'Play Puzzles ›'
                        : 'Next ›'
                      : '›'}
                  </button>
                </div>
              )}

              {(mode === MODE_PUZZLES || mode === MODE_CUSTOM) && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={isGenerating}
                  onClick={handleGenerateFresh}
                >
                  {isGenerating ? 'Fetching...' : '+ Fetch New Puzzles'}
                </button>
              )}
            </div>
          )}

          {!sprintActive && mode !== MODE_BATTLE && history.attempts.length > 0 && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>My Puzzle History</h3>
              <p className="muted" style={{ marginTop: 0 }}>
                Total Solved: <strong>{history.solved_count}</strong> · Streak:{' '}
                <strong>{history.current_streak}</strong> · Best:{' '}
                <strong>{history.best_streak}</strong>
              </p>
              {history.attempts.length === 0 ? (
                <p className="muted" style={{ marginBottom: 0 }}>
                  No attempts recorded yet.
                </p>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>Puzzle</th>
                      <th>Move</th>
                      <th>Result</th>
                    </tr>
                  </thead>
                  <tbody>
                    {history.attempts.slice(0, PUZZLE_HISTORY_DISPLAY_LIMIT).map((attempt) => (
                      <tr key={attempt.id}>
                        <td>{attempt.puzzle_title}</td>
                        <td>{attempt.submitted_moves.join(', ')}</td>
                        <td>
                          <span
                            className={`badge ${
                              attempt.is_correct ? 'badge-active' : 'badge-suspended'
                            }`}
                          >
                            {attempt.is_correct ? 'SOLVED' : 'RETRY'}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}
        </div>
      </div>

      {pendingPromotion && activePuzzle && (
        <PromotionModal
          color={activePuzzle.turn}
          onSelect={(pieceCode) => {
            submitMove(pendingPromotion.fromSquare, pendingPromotion.toSquare, pieceCode)
            setPendingPromotion(null)
          }}
          onCancel={() => setPendingPromotion(null)}
        />
      )}
    </div>
  )
}
