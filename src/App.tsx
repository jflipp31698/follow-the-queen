import { useState, useEffect, useCallback, useRef } from 'react';
import { PlayingCard, type CardType } from './components/PlayingCard';
import { sfx } from './audio/sfx';
import queenRunningImg from './assets/queen-running.jpg';
import './App.css';

type Screen = 'title' | 'game';
type GamePhase = 'idle' | 'reveal' | 'shuffling' | 'pick' | 'revealing_pick' | 'result';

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

export function App() {
  const [screen, setScreen] = useState<Screen>('title');
  const [menuOpen, setMenuOpen] = useState<boolean>(false);
  const [phase, setPhase] = useState<GamePhase>('idle');
  const [cards, setCards] = useState<CardState[]>(INITIAL_CARDS);
  const [focusedSlot, setFocusedSlot] = useState<number>(1);
  const [wonRound, setWonRound] = useState<boolean | null>(null);

  // Money & streak state
  const [bankedMoney, setBankedMoney] = useState<number>(1);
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
  const [showLostOverlay, setShowLostOverlay] = useState<boolean>(false);
  const [muted, setMuted] = useState<boolean>(false);

  const isAnimatingRef = useRef(false);
  const pausedRef = useRef(false);
  const runIdRef = useRef(0);
  const cardsRef = useRef<CardState[]>(INITIAL_CARDS);

  useEffect(() => {
    cardsRef.current = cards;
  }, [cards]);

  useEffect(() => {
    pausedRef.current = menuOpen;
  }, [menuOpen]);

  useEffect(() => {
    if (bankedMoney > bestBankroll) {
      setBestBankroll(bankedMoney);
      localStorage.setItem(BEST_BANKROLL_KEY, String(bankedMoney));
    }
  }, [bankedMoney, bestBankroll]);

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

  // Speed scales slightly with streakRound
  const swapDurationMs = Math.max(150, 340 - (streakRound - 1) * 32);
  const swapCount = Math.min(12, 5 + (streakRound - 1) * 2);

  const startRound = useCallback(
    async (potAmount: number, roundNum: number, skipDeduct = false) => {
      if (isAnimatingRef.current) return;
      isAnimatingRef.current = true;
      const runId = ++runIdRef.current;

      setWonRound(null);
      setCurrentPot(potAmount);
      setStreakRound(roundNum);
      if (roundNum === 1 && !skipDeduct) {
        if (bankedMoney - 1 < 0) {
          isAnimatingRef.current = false;
          setPhase('idle');
          setWonRound(null);
          setCards(INITIAL_CARDS);
          setScreen('title');
          return;
        }
        setBankedMoney((prev) => prev - 1);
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

      setFocusedSlot(1);
      setPhase('pick');
      isAnimatingRef.current = false;
    },
    [swapCount, swapDurationMs, wait, bankedMoney]
  );

  const handlePickSlot = useCallback(
    async (slot: number) => {
      if (phase !== 'pick' || isAnimatingRef.current || menuOpen) return;
      isAnimatingRef.current = true;
      const runId = ++runIdRef.current;

      const pickedCard = cards.find((c) => c.slot === slot);
      if (!pickedCard) {
        isAnimatingRef.current = false;
        return;
      }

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

      // Reveal remaining two cards
      sfx.playFlip();
      setCards((prev) => prev.map((c) => ({ ...c, faceUp: true })));
      setPhase('result');

      if (pickedCard.type === 'queen') {
        setWonRound(true);
        setCurrentStreak((prev) => {
          const next = prev + 1;
          setHighestStreak((best) => Math.max(best, next));
          return next;
        });
        sfx.playWin();
      } else {
        setWonRound(false);
        setCurrentStreak(0);
        sfx.playLose();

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
    [phase, cards, bankedMoney, menuOpen, wait]
  );

  const handleDoubleOrNothing = useCallback(() => {
    startRound(currentPot * 2, streakRound + 1);
  }, [startRound, currentPot, streakRound]);

  const handleKeepWinnings = useCallback(() => {
    sfx.playCashOut();
    setBankedMoney((prev) => prev + currentPot - 1);
    startRound(1, 1, true);
  }, [startRound, currentPot]);

  const handlePlayAgain = useCallback(() => {
    startRound(1, 1);
  }, [startRound]);

  const handleStartGame = useCallback(() => {
    setBankedMoney(1);
    setCurrentStreak(0);
    setScreen('game');
    setPhase('idle');
    setCards(INITIAL_CARDS);
    setMenuOpen(false);
  }, []);

  const handleReturnToTitle = useCallback(() => {
    runIdRef.current += 1;
    isAnimatingRef.current = false;
    setShowLostOverlay(false);
    setCurrentStreak(0);
    setMenuOpen(false);
    setPhase('idle');
    setWonRound(null);
    setCards(INITIAL_CARDS);
    setScreen('title');
  }, []);

  // Keyboard navigation & shortcuts
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (screen === 'title') {
        if (e.key === 'e' || e.key === 'E' || e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          handleStartGame();
        }
        return;
      }

      // Toggle pause menu with P (or Escape when menu is open or not on win-result)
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
          startRound(1, 1);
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
    phase,
    focusedSlot,
    wonRound,
    handleStartGame,
    startRound,
    handlePickSlot,
    handleDoubleOrNothing,
    handleKeepWinnings,
    handlePlayAgain,
  ]);

  return (
    <div className="game-table">
      {/* Top-left Menu Button (visible in game) */}
      {screen === 'game' && (
        <div className="hud-top-left">
          <button
            className="menu-btn"
            onClick={() => setMenuOpen((prev) => !prev)}
            aria-label={menuOpen ? 'Resume game' : 'Open menu'}
          >
            <span>{menuOpen ? '▶' : '⏸'}</span>
            <span>Menu</span>
          </button>
        </div>
      )}

      {/* Top-right Money & Streak HUD (visible in game) */}
      {screen === 'game' && (
        <header className="hud-top-right">
          <div className="streak-badge" title="Current Win Streak">
            <span>🔥</span>
            <span>{currentStreak}</span>
          </div>
          <div className="money-badge" aria-label={`Banked money: $${bankedMoney}`}>
            <span className="dollar-sign">$</span>
            <span className="money-amount">{bankedMoney}</span>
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

          <div className="actions-area">
            <button className="btn-weathered btn-light title-start-btn" onClick={handleStartGame}>
              Start Game
              <span className="btn-keycap">E</span>
            </button>
          </div>
        </main>
      ) : (
        /* Main Game Stage */
        <main className="stage">
          {/* Status Heading */}
          <div className="status-area">
            {phase === 'idle' && <h1 className="status-title">Ready to Play</h1>}
            {phase === 'reveal' && <h1 className="status-title subtle">Watch the Queen…</h1>}
            {phase === 'shuffling' && <h1 className="status-title subtle">Shuffling…</h1>}
            {(phase === 'pick' || phase === 'revealing_pick') && (
              <h1 className="status-title subtle">
                Pick the Queen <span className="pot-pill">Pot: ${currentPot}</span>
              </h1>
            )}
            {phase === 'result' && (
              <h1 className={`status-title ${wonRound ? 'won' : 'lost'}`}>
                {wonRound ? 'You won' : 'You lost'}
              </h1>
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
                canPick={phase === 'pick' && !menuOpen}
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
            {phase === 'idle' && (
              <button className="btn-weathered btn-light" onClick={() => startRound(1, 1)}>
                Bet <span className="btn-dollar">$</span>1
                <span className="btn-keycap">E</span>
              </button>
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
                  Play Again (<span className="btn-dollar">$</span>1)
                  <span className="btn-keycap">E</span>
                </button>
              </div>
            )}
          </div>
        </main>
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
              <button className="btn-weathered btn-dark menu-item-btn" onClick={handleReturnToTitle}>
                Return to Title
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
