import { useState, useEffect, useCallback, useRef } from 'react';
import { PlayingCard, type CardType } from './components/PlayingCard';
import { HamburgerIcon } from './components/Icons';
import { sfx } from './audio/sfx';
import {
  ACHIEVEMENTS,
  ACHIEVEMENTS_STORAGE_KEY,
  loadUnlockedAchievements,
  type Achievement,
  type AchievementId,
} from './game/achievements';
import queenRunningImg from './assets/queen-running.jpg';
import './App.css';

type Screen = 'title' | 'game';
type GameMode = 'classic' | 'million';
type PowerUpType = 'slow_mo' | 'second_chance';
type GamePhase =
  | 'idle'
  | 'reveal'
  | 'shuffling'
  | 'pick'
  | 'revealing_pick'
  | 'powerup_choice'
  | 'result'
  | 'million_win';

interface CardState {
  id: number;
  type: CardType;
  slot: number; // 0, 1, 2
  arcY: number;
  faceUp: boolean;
}

const INITIAL_CARDS: CardState[] = [
  { id: 0, type: 'joker', slot: 0, arcY: 0, faceUp: true },
  { id: 1, type: 'queen', slot: 1, arcY: 0, faceUp: true },
  { id: 2, type: 'joker', slot: 2, arcY: 0, faceUp: true },
];

const BEST_BANKROLL_KEY = 'ftq_best_bankroll';
const STREAK_STORAGE_KEY = 'ftq_highest_streak';
const MILLION_GOAL = 1_000_000;

const CONFETTI_PIECES = Array.from({ length: 48 }, (_, i) => ({
  id: i,
  left: `${(i * 37) % 100}%`,
  delay: `${(i % 12) * 0.14}s`,
  duration: `${2.2 + (i % 5) * 0.35}s`,
  color: ['#facc15', '#22c55e', '#ef4444', '#f8fafc', '#fde047'][i % 5],
}));

export function App() {
  const [screen, setScreen] = useState<Screen>('title');
  const [gameMode, setGameMode] = useState<GameMode>('classic');
  const [menuOpen, setMenuOpen] = useState<boolean>(false);
  const [achievementsOpen, setAchievementsOpen] = useState<boolean>(false);
  const [phase, setPhase] = useState<GamePhase>('idle');
  const [cards, setCards] = useState<CardState[]>(INITIAL_CARDS);
  const [focusedSlot, setFocusedSlot] = useState<number>(1);
  const [wonRound, setWonRound] = useState<boolean | null>(null);
  const [secondChanceNotice, setSecondChanceNotice] = useState<boolean>(false);

  // Money & streak state
  const [bankedMoney, setBankedMoney] = useState<number>(1);
  const [betAmount, setBetAmount] = useState<number>(1);
  const [dollarsRemaining, setDollarsRemaining] = useState<number>(MILLION_GOAL);
  const [bestBankroll, setBestBankroll] = useState<number>(() => {
    const saved = localStorage.getItem(BEST_BANKROLL_KEY);
    return saved ? parseInt(saved, 10) || 1 : 1;
  });
  const [highestStreak, setHighestStreak] = useState<number>(() => {
    const saved = localStorage.getItem(STREAK_STORAGE_KEY);
    return saved ? parseInt(saved, 10) || 0 : 0;
  });
  const [currentPot, setCurrentPot] = useState<number>(1);
  const [streakRound, setStreakRound] = useState<number>(1);
  const [currentStreak, setCurrentStreak] = useState<number>(0);
  const [activePowerUp, setActivePowerUp] = useState<PowerUpType | null>(null);
  const [showLostOverlay, setShowLostOverlay] = useState<boolean>(false);
  const [muted, setMuted] = useState<boolean>(false);

  // Achievements state
  const [unlockedAchievements, setUnlockedAchievements] = useState<AchievementId[]>(() =>
    loadUnlockedAchievements()
  );
  const [toastAchievement, setToastAchievement] = useState<Achievement | null>(null);

  const isAnimatingRef = useRef(false);
  const pausedRef = useRef(false);
  const runIdRef = useRef(0);
  const cardsRef = useRef<CardState[]>(INITIAL_CARDS);
  const toastTimerRef = useRef<number | null>(null);

  useEffect(() => {
    cardsRef.current = cards;
  }, [cards]);

  useEffect(() => {
    pausedRef.current = menuOpen || achievementsOpen;
  }, [menuOpen, achievementsOpen]);

  const unlockAchievement = useCallback((id: AchievementId) => {
    setUnlockedAchievements((prev) => {
      if (prev.includes(id)) return prev;
      const next = [...prev, id];
      localStorage.setItem(ACHIEVEMENTS_STORAGE_KEY, JSON.stringify(next));
      const found = ACHIEVEMENTS.find((a) => a.id === id);
      if (found) {
        setToastAchievement(found);
        if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
        toastTimerRef.current = window.setTimeout(() => {
          setToastAchievement(null);
        }, 3200);
      }
      return next;
    });
  }, []);

  useEffect(() => {
    if (bankedMoney > bestBankroll) {
      setBestBankroll(bankedMoney);
      localStorage.setItem(BEST_BANKROLL_KEY, String(bankedMoney));
    }
    if (bankedMoney >= 10) unlockAchievement('ten_spot');
    if (bankedMoney >= 100) unlockAchievement('high_roller');
  }, [bankedMoney, bestBankroll, unlockAchievement]);

  useEffect(() => {
    localStorage.setItem(STREAK_STORAGE_KEY, String(highestStreak));
  }, [highestStreak]);

  const toggleMute = () => {
    sfx.muted = !muted;
    setMuted(!muted);
  };

  // Pause-aware & cancellation-aware sleep
  const wait = useCallback((ms: number, runId: number) => {
    return new Promise<boolean>((resolve) => {
      let elapsed = 0;
      const step = 30;
      const timer = setInterval(() => {
        if (runIdRef.current !== runId) {
          clearInterval(timer);
          resolve(false);
          return;
        }
        if (!pausedRef.current) {
          elapsed += step;
          if (elapsed >= ms) {
            clearInterval(timer);
            resolve(true);
          }
        }
      }, step);
    });
  }, []);

  // Speed scales slightly with streakRound; Slow-Mo power-up slows shuffle by 50%
  const baseSwapDurationMs = Math.max(150, 340 - (streakRound - 1) * 32);
  const swapDurationMs =
    gameMode === 'million' && activePowerUp === 'slow_mo'
      ? Math.round(baseSwapDurationMs * 1.5)
      : baseSwapDurationMs;
  const swapCount = Math.min(12, 5 + (streakRound - 1) * 2);

  const startRound = useCallback(
    async (
      wagerOrPot: number,
      roundNum: number,
      skipDeduct = false,
      consumeSlowMo = false
    ) => {
      if (isAnimatingRef.current) return;
      isAnimatingRef.current = true;
      const runId = ++runIdRef.current;

      // On round 1, wagerOrPot is the bet placed; winning pays 2x the wager.
      // On Double or Nothing (roundNum > 1), wagerOrPot is already the doubled payout.
      const payoutPot = roundNum === 1 ? wagerOrPot * 2 : wagerOrPot;

      setWonRound(null);
      setSecondChanceNotice(false);
      setCurrentPot(payoutPot);
      setStreakRound(roundNum);
      if (roundNum === 1 && !skipDeduct) {
        if (bankedMoney - wagerOrPot < 0) {
          isAnimatingRef.current = false;
          setPhase('idle');
          setWonRound(null);
          setCards(INITIAL_CARDS);
          setScreen('title');
          return;
        }
        setBankedMoney((prev) => prev - wagerOrPot);
      }

      // Keep cards in their previous positions, just ensure they are face-up
      const startingCards = cardsRef.current.map((c) => ({ ...c, arcY: 0, faceUp: true }));
      setCards(startingCards);
      setPhase('reveal');

      // Show Queen briefly
      if (!(await wait(950, runId))) {
        isAnimatingRef.current = false;
        return;
      }

      // Flip face down
      sfx.playFlip();
      setCards((prev) => prev.map((c) => ({ ...c, faceUp: false })));
      setPhase('shuffling');
      if (!(await wait(450, runId))) {
        isAnimatingRef.current = false;
        return;
      }

      // Perform pure 2-card swaps
      const currentSlots = startingCards.map((c) => c.slot);
      let lastPair = '';

      for (let i = 0; i < swapCount; i++) {
        let a = Math.floor(Math.random() * 3);
        let b = Math.floor(Math.random() * 3);
        while (b === a || `${Math.min(a, b)}-${Math.max(a, b)}` === lastPair) {
          a = Math.floor(Math.random() * 3);
          b = Math.floor(Math.random() * 3);
        }
        lastPair = `${Math.min(a, b)}-${Math.max(a, b)}`;

        const cardIdxA = currentSlots.indexOf(a);
        const cardIdxB = currentSlots.indexOf(b);

        currentSlots[cardIdxA] = b;
        currentSlots[cardIdxB] = a;

        sfx.playSwap();

        // Arc one card up and one card down for visual clarity
        setCards((prev) =>
          prev.map((c, idx) => {
            if (idx === cardIdxA) return { ...c, slot: b, arcY: -28 };
            if (idx === cardIdxB) return { ...c, slot: a, arcY: 28 };
            return { ...c, arcY: 0 };
          })
        );

        if (!(await wait(swapDurationMs * 0.65, runId))) {
          isAnimatingRef.current = false;
          return;
        }

        // Settle arcY back to 0
        setCards((prev) => prev.map((c) => ({ ...c, arcY: 0 })));
        if (!(await wait(swapDurationMs * 0.45, runId))) {
          isAnimatingRef.current = false;
          return;
        }
      }

      if (consumeSlowMo) {
        setActivePowerUp(null);
      }

      setFocusedSlot(1);
      setPhase('pick');
      isAnimatingRef.current = false;
    },
    [swapCount, swapDurationMs, wait, bankedMoney]
  );

  const handlePickSlot = useCallback(
    async (slot: number) => {
      if (phase !== 'pick' || isAnimatingRef.current || menuOpen || achievementsOpen) return;

      const pickedCard = cards.find((c) => c.slot === slot);
      if (!pickedCard || pickedCard.faceUp) return;

      isAnimatingRef.current = true;
      const runId = ++runIdRef.current;

      // Flip picked card first for 0.4s suspense
      setPhase('revealing_pick');
      sfx.playFlip();
      setCards((prev) =>
        prev.map((c) => (c.slot === slot ? { ...c, faceUp: true } : c))
      );

      if (!(await wait(400, runId))) {
        isAnimatingRef.current = false;
        return;
      }

      // Second Chance Power-Up check (Million Dollar Run only)
      if (
        pickedCard.type !== 'queen' &&
        gameMode === 'million' &&
        activePowerUp === 'second_chance'
      ) {
        setActivePowerUp(null);
        setSecondChanceNotice(true);
        sfx.playSwap();
        setPhase('pick');
        isAnimatingRef.current = false;
        return;
      }

      // Reveal remaining two cards
      sfx.playFlip();
      setCards((prev) => prev.map((c) => ({ ...c, faceUp: true })));

      if (pickedCard.type === 'queen') {
        const nextStreak = currentStreak + 1;
        setWonRound(true);
        setCurrentStreak(nextStreak);
        setHighestStreak((best) => Math.max(best, nextStreak));
        sfx.playWin();

        unlockAchievement('first_win');
        if (nextStreak >= 3) unlockAchievement('hot_streak');
        if (nextStreak >= 5) unlockAchievement('unstoppable');

        if (gameMode === 'million' && nextStreak % 3 === 0) {
          setPhase('powerup_choice');
        } else {
          setPhase('result');
        }
      } else {
        setWonRound(false);
        setCurrentStreak(0);
        setActivePowerUp(null);
        sfx.playLose();
        setPhase('result');

        if (bankedMoney <= 0) {
          setShowLostOverlay(true);
          if (await wait(3000, runId)) {
            setShowLostOverlay(false);
            setPhase('idle');
            setWonRound(null);
            setCards(INITIAL_CARDS);
            setScreen('title');
          }
        }
      }

      isAnimatingRef.current = false;
    },
    [
      phase,
      cards,
      bankedMoney,
      menuOpen,
      achievementsOpen,
      wait,
      gameMode,
      activePowerUp,
      currentStreak,
      unlockAchievement,
    ]
  );

  const handleDoubleOrNothing = useCallback(() => {
    startRound(currentPot * 2, streakRound + 1, false, activePowerUp === 'slow_mo');
  }, [startRound, currentPot, streakRound, activePowerUp]);

  const handleKeepWinnings = useCallback(() => {
    sfx.playCashOut();

    if (gameMode === 'million') {
      const nextBanked = bankedMoney + currentPot;
      setBankedMoney(nextBanked);
      const nextRemaining = Math.max(0, dollarsRemaining - currentPot);
      setDollarsRemaining(nextRemaining);

      if (nextRemaining === 0) {
        sfx.playWin();
        setPhase('million_win');
        return;
      }

      setBetAmount((prev) => Math.max(1, Math.min(prev, nextBanked)));
      setWonRound(null);
      setStreakRound(1);
      setPhase('idle');
      return;
    }

    setBankedMoney((prev) => prev + currentPot - 1);
    startRound(1, 1, true, activePowerUp === 'slow_mo');
  }, [startRound, currentPot, gameMode, bankedMoney, dollarsRemaining, activePowerUp]);

  const handleChoosePowerUp = useCallback(
    (powerUp: PowerUpType) => {
      sfx.playCashOut();
      unlockAchievement('power_player');
      setActivePowerUp(powerUp);
      // Ensure at least $1 in bank if player went All-In on the 3-streak round
      const nextBanked = Math.max(1, bankedMoney);
      setBankedMoney(nextBanked);
      setBetAmount((prev) => Math.max(1, Math.min(prev, nextBanked)));
      setWonRound(null);
      setStreakRound(1);
      setPhase('idle');
    },
    [bankedMoney, unlockAchievement]
  );

  const handlePlayAgain = useCallback(() => {
    if (gameMode === 'million') {
      setBetAmount((prev) => Math.max(1, Math.min(prev, Math.max(1, bankedMoney))));
      setWonRound(null);
      setStreakRound(1);
      setPhase('idle');
      return;
    }
    startRound(1, 1, false, activePowerUp === 'slow_mo');
  }, [gameMode, bankedMoney, startRound, activePowerUp]);

  const handleStartGame = useCallback((mode: GameMode) => {
    setGameMode(mode);
    setBankedMoney(1);
    setBetAmount(1);
    setDollarsRemaining(MILLION_GOAL);
    setCurrentStreak(0);
    setActivePowerUp(null);
    setSecondChanceNotice(false);
    setScreen('game');
    setPhase('idle');
    setCards(INITIAL_CARDS);
    setMenuOpen(false);
    setAchievementsOpen(false);
  }, []);

  const handleReturnToTitle = useCallback(() => {
    runIdRef.current += 1;
    isAnimatingRef.current = false;
    setShowLostOverlay(false);
    setCurrentStreak(0);
    setActivePowerUp(null);
    setSecondChanceNotice(false);
    setMenuOpen(false);
    setAchievementsOpen(false);
    setPhase('idle');
    setWonRound(null);
    setCards(INITIAL_CARDS);
    setScreen('title');
  }, []);

  // Keyboard navigation & shortcuts
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (achievementsOpen) {
        if (e.key === 'Escape') {
          e.preventDefault();
          setAchievementsOpen(false);
        }
        return;
      }

      if (screen === 'title') {
        if (e.key === 'e' || e.key === 'E' || e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          handleStartGame('classic');
        }
        return;
      }

      if (e.key === 'p' || e.key === 'P') {
        e.preventDefault();
        setMenuOpen((prev) => !prev);
        return;
      }

      if (menuOpen) {
        if (e.key === 'Escape') {
          e.preventDefault();
          setMenuOpen(false);
        }
        return;
      }

      if (phase === 'idle') {
        if (e.key === 'e' || e.key === 'E' || e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          const wager = gameMode === 'million' ? Math.max(1, Math.min(betAmount, bankedMoney)) : 1;
          startRound(wager, 1, false, activePowerUp === 'slow_mo');
        }
        return;
      }

      if (phase === 'pick') {
        if (e.key === 'ArrowLeft' || e.key === 'a' || e.key === 'A') {
          e.preventDefault();
          setFocusedSlot((prev) => (prev > 0 ? prev - 1 : 2));
        } else if (e.key === 'ArrowRight' || e.key === 'd' || e.key === 'D') {
          e.preventDefault();
          setFocusedSlot((prev) => (prev < 2 ? prev + 1 : 0));
        } else if (e.key === 'e' || e.key === 'E' || e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          handlePickSlot(focusedSlot);
        }
        return;
      }

      if (phase === 'result') {
        if (e.key === 'e' || e.key === 'E' || e.key === 'Enter') {
          e.preventDefault();
          if (wonRound) {
            handleDoubleOrNothing();
          } else {
            handlePlayAgain();
          }
        } else if ((e.key === 'q' || e.key === 'Q' || e.key === 'Escape') && wonRound) {
          e.preventDefault();
          handleKeepWinnings();
        }
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    screen,
    menuOpen,
    achievementsOpen,
    phase,
    focusedSlot,
    wonRound,
    activePowerUp,
    gameMode,
    betAmount,
    bankedMoney,
    handleStartGame,
    startRound,
    handlePickSlot,
    handleDoubleOrNothing,
    handleKeepWinnings,
    handlePlayAgain,
  ]);

  return (
    <div className="game-table">
      {/* Title Screen Top-Right Sound Control */}
      {screen === 'title' && (
        <header className="hud-bar title-hud-bar">
          <div className="hud-right">
            <button
              className="menu-btn sound-toggle-btn"
              onClick={toggleMute}
              aria-label={muted ? 'Unmute sound' : 'Mute sound'}
              title={muted ? 'Sound: Off' : 'Sound: On'}
            >
              {muted ? '🔇' : '🔊'}
            </button>
          </div>
        </header>
      )}

      {/* Responsive Top HUD Bar (visible in game) */}
      {screen === 'game' && (
        <header className="hud-bar">
          <div className="hud-left">
            <button
              className="menu-btn"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-label={menuOpen ? 'Resume game' : 'Open menu'}
            >
              <HamburgerIcon size={18} />
            </button>

            {gameMode === 'million' && activePowerUp && (
              <div className="powerup-hud-pill" title="Active Power-Up">
                <span>{activePowerUp === 'slow_mo' ? '🐢 Slow-Mo' : '🛡️ 2nd Chance'}</span>
              </div>
            )}
          </div>

          <div className="hud-right">
            {currentStreak > 0 && (
              <div className="streak-badge" title="Current Win Streak">
                <span>🔥</span>
                <span>{currentStreak}</span>
              </div>
            )}
            <div className="money-badge" aria-label={`Banked money: $${bankedMoney}`}>
              <span className="dollar-sign">$</span>
              <span className="money-amount">{bankedMoney}</span>
            </div>
            {gameMode === 'million' && (
              <div
                className="remaining-badge"
                title="Dollars Remaining to $1,000,000"
                aria-label={`Dollars remaining: $${dollarsRemaining.toLocaleString()}`}
              >
                <span className="remaining-label">Remaining:</span>
                <span className="dollar-sign">$</span>
                <span className="money-amount">{dollarsRemaining.toLocaleString()}</span>
              </div>
            )}
          </div>
        </header>
      )}

      {/* Title Screen */}
      {screen === 'title' ? (
        <main className="stage title-stage">
          <div className="title-header">
            <h1 className="title-logo">Follow the Queen</h1>
            <p className="title-subtitle">Track the Queen of Hearts. Double or Nothing.</p>
            <div className="title-stats">
              <span className="title-stat-pill">
                <span className="dollar-sign">$</span> Best: ${bestBankroll}
              </span>
              <span className="title-stat-pill">🔥 Best Streak: {highestStreak}</span>
            </div>
          </div>

          <div className="title-art-wrapper">
            <img
              src={queenRunningImg}
              alt="Queen of Hearts running"
              className="title-queen-art"
            />
          </div>

          <div className="actions-area title-actions">
            <div className="title-mode-buttons">
              <button
                className="btn-weathered btn-light title-start-btn"
                onClick={() => handleStartGame('classic')}
              >
                Classic
              </button>
              <button
                className="btn-weathered btn-gold title-start-btn"
                onClick={() => handleStartGame('million')}
              >
                Million Dollar Run
              </button>
            </div>
            <button
              className="btn-weathered btn-dark achievements-open-btn"
              onClick={() => setAchievementsOpen(true)}
            >
              🏆 Achievements ({unlockedAchievements.length}/{ACHIEVEMENTS.length})
            </button>
          </div>
        </main>
      ) : (
        /* Main Game Stage */
        <main className="stage">
          {/* Status Heading */}
          <div className="status-area">
            {phase === 'idle' && (
              <h1 className="status-title">
                {gameMode === 'million' ? 'Million Dollar Run' : 'Classic Mode'}
              </h1>
            )}
            {phase === 'reveal' && <h1 className="status-title subtle">Watch the Queen…</h1>}
            {phase === 'shuffling' && <h1 className="status-title subtle">Shuffling…</h1>}
            {(phase === 'pick' || phase === 'revealing_pick') && (
              <h1 className="status-title subtle">
                {secondChanceNotice ? 'Second Chance! Pick again' : 'Pick the Queen'}{' '}
                <span className="pot-pill">Pot: ${currentPot}</span>
              </h1>
            )}
            {phase === 'powerup_choice' && (
              <h1 className="status-title won">3-Streak! Choose a Power-Up</h1>
            )}
            {phase === 'result' && (
              <h1 className={`status-title ${wonRound ? 'won' : 'lost'}`}>
                {wonRound ? 'You won' : 'You lost'}
              </h1>
            )}
            {phase === 'million_win' && (
              <h1 className="status-title won">🏆 $1,000,000 Complete!</h1>
            )}
          </div>

          {/* 3-Card Row */}
          <div className="cards-container">
            {cards.map((card) => (
              <PlayingCard
                key={card.id}
                type={card.type}
                faceUp={card.faceUp}
                isFocused={focusedSlot === card.slot}
                canPick={phase === 'pick' && !menuOpen && !achievementsOpen && !card.faceUp}
                isSwapping={phase === 'shuffling' && card.arcY !== 0}
                slotIndex={card.slot}
                arcY={card.arcY}
                swapDurationMs={phase === 'shuffling' ? swapDurationMs : 220}
                onSelect={() => handlePickSlot(card.slot)}
                onHover={() => setFocusedSlot(card.slot)}
              />
            ))}
          </div>

          {/* Action Buttons */}
          <div className="actions-area">
            {phase === 'idle' && gameMode === 'classic' && (
              <button
                className="btn-weathered btn-light"
                onClick={() => startRound(1, 1, false, false)}
              >
                Bet <span className="btn-dollar">$</span>1
                <span className="btn-keycap">E</span>
              </button>
            )}

            {phase === 'idle' && gameMode === 'million' && (
              <div className="bet-controls">
                {bankedMoney > 1 && (
                  <div className="bet-slider-row">
                    <span className="bet-bound">$1</span>
                    <input
                      type="range"
                      className="bet-slider"
                      min={1}
                      max={bankedMoney}
                      value={Math.max(1, Math.min(betAmount, bankedMoney))}
                      onChange={(e) => setBetAmount(Number(e.target.value))}
                      aria-label="Bet amount"
                    />
                    <span className="bet-bound">${bankedMoney.toLocaleString()}</span>
                  </div>
                )}
                <div className="result-buttons">
                  <button
                    className="btn-weathered btn-light"
                    onClick={() => {
                      const wager = Math.max(1, Math.min(betAmount, bankedMoney));
                      startRound(wager, 1, false, activePowerUp === 'slow_mo');
                    }}
                  >
                    Bet <span className="btn-dollar">$</span>
                    {Math.max(1, Math.min(betAmount, bankedMoney)).toLocaleString()}
                    <span className="btn-keycap">E</span>
                  </button>
                  {bankedMoney > 1 && (
                    <button
                      className="btn-weathered btn-gold"
                      onClick={() => {
                        setBetAmount(bankedMoney);
                        startRound(bankedMoney, 1, false, activePowerUp === 'slow_mo');
                      }}
                    >
                      All-In (<span className="btn-dollar">$</span>
                      {bankedMoney.toLocaleString()})
                    </button>
                  )}
                </div>
              </div>
            )}

            {phase === 'powerup_choice' && (
              <div className="result-buttons">
                <button
                  className="btn-weathered btn-light"
                  onClick={() => handleChoosePowerUp('slow_mo')}
                >
                  🐢 Slow-Mo Shuffle
                </button>
                <button
                  className="btn-weathered btn-dark"
                  onClick={() => handleChoosePowerUp('second_chance')}
                >
                  🛡️ Second Chance
                </button>
              </div>
            )}

            {phase === 'result' && wonRound && (
              <div className="result-buttons">
                <button className="btn-weathered btn-light" onClick={handleDoubleOrNothing}>
                  Double or Nothing (<span className="btn-dollar">$</span>{currentPot * 2})
                  <span className="btn-keycap">E</span>
                </button>
                <button className="btn-weathered btn-dark" onClick={handleKeepWinnings}>
                  Keep Winnings (<span className="btn-dollar">$</span>{currentPot})
                  <span className="btn-keycap">Q</span>
                </button>
              </div>
            )}

            {phase === 'result' && !wonRound && (
              <div className="result-buttons">
                <button className="btn-weathered btn-light" onClick={handlePlayAgain}>
                  {gameMode === 'million' ? 'Next Bet' : 'Play Again ($1)'}
                  <span className="btn-keycap">E</span>
                </button>
              </div>
            )}

            {phase === 'million_win' && (
              <div className="result-buttons">
                <button className="btn-weathered btn-gold" onClick={handleReturnToTitle}>
                  Return to Title
                </button>
              </div>
            )}
          </div>
        </main>
      )}

      {/* Celebratory $1,000,000 Confetti Burst */}
      {phase === 'million_win' && (
        <div className="confetti-layer" aria-hidden="true">
          {CONFETTI_PIECES.map((p) => (
            <span
              key={p.id}
              className="confetti-piece"
              style={{
                left: p.left,
                animationDelay: p.delay,
                animationDuration: p.duration,
                backgroundColor: p.color,
              }}
            />
          ))}
        </div>
      )}

      {/* Achievement Toast */}
      {toastAchievement && (
        <div className="achievement-toast" role="status">
          <span className="toast-icon">{toastAchievement.icon}</span>
          <div>
            <div className="toast-label">Achievement Unlocked</div>
            <div className="toast-title">{toastAchievement.title}</div>
          </div>
        </div>
      )}

      {/* Large "Busted! Out of money." Bust Overlay */}
      {showLostOverlay && (
        <div className="lost-overlay" role="alert">
          <h2 className="lost-overlay-text">Busted! Out of money.</h2>
        </div>
      )}

      {/* Pause Menu Overlay */}
      {menuOpen && (
        <div className="menu-overlay" role="dialog" aria-modal="true" aria-label="Game Menu">
          <div className="menu-panel">
            <h2 className="menu-title">Paused</h2>
            <div className="menu-actions">
              <button className="btn-weathered btn-light menu-item-btn" onClick={() => setMenuOpen(false)}>
                ▶ Resume
              </button>
              <button className="btn-weathered btn-dark menu-item-btn" onClick={toggleMute}>
                {muted ? '🔇 Sound: Off' : '🔊 Sound: On'}
              </button>
              <button
                className="btn-weathered btn-dark menu-item-btn"
                onClick={() => setAchievementsOpen(true)}
              >
                🏆 Achievements ({unlockedAchievements.length}/{ACHIEVEMENTS.length})
              </button>
              <button className="btn-weathered btn-dark menu-item-btn" onClick={handleReturnToTitle}>
                Return to Title
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Achievements Modal */}
      {achievementsOpen && (
        <div className="menu-overlay" role="dialog" aria-modal="true" aria-label="Achievements">
          <div className="menu-panel achievements-panel">
            <h2 className="menu-title">
              🏆 Achievements ({unlockedAchievements.length}/{ACHIEVEMENTS.length})
            </h2>
            <div className="achievements-list">
              {ACHIEVEMENTS.map((ach) => {
                const unlocked = unlockedAchievements.includes(ach.id);
                return (
                  <div
                    key={ach.id}
                    className={`achievement-row ${unlocked ? 'is-unlocked' : 'is-locked'}`}
                  >
                    <span className="achievement-icon">{unlocked ? ach.icon : '🔒'}</span>
                    <div className="achievement-info">
                      <div className="achievement-name">{ach.title}</div>
                      <div className="achievement-desc">{ach.description}</div>
                    </div>
                  </div>
                );
              })}
            </div>
            <button
              className="btn-weathered btn-light menu-item-btn"
              onClick={() => setAchievementsOpen(false)}
            >
              Close
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
