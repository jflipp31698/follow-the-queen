import React from 'react';

export type CardType = 'queen' | 'joker';

interface PlayingCardProps {
  type: CardType;
  faceUp: boolean;
  isFocused: boolean;
  canPick: boolean;
  isSwapping?: boolean;
  slotIndex: number;
  arcY: number;
  swapDurationMs: number;
  onSelect: () => void;
  onHover: () => void;
}

export const PlayingCard: React.FC<PlayingCardProps> = ({
  type,
  faceUp,
  isFocused,
  canPick,
  isSwapping = false,
  slotIndex,
  arcY,
  swapDurationMs,
  onSelect,
  onHover,
}) => {
  // Slot 0 = left (-1), Slot 1 = center (0), Slot 2 = right (+1)
  const offsetMultiplier = slotIndex - 1;

  return (
    <div
      className={`card-slot ${isFocused && canPick ? 'is-focused' : ''} ${canPick ? 'can-pick' : ''} ${
        isSwapping ? 'is-swapping' : ''
      }`}
      style={{
        transform: `translateX(calc(${offsetMultiplier} * var(--card-gap))) translateY(${arcY}px) scale(${
          isFocused && canPick ? 1.22 : 1
        })`,
        transition: `transform ${swapDurationMs}ms cubic-bezier(0.22, 1, 0.36, 1)`,
        zIndex: isFocused && canPick ? 20 : arcY !== 0 ? 15 : 10,
      }}
      onClick={() => {
        if (!canPick) return;
        const isCoarse = window.matchMedia?.('(pointer: coarse)').matches;
        if (isCoarse && !isFocused) {
          onHover();
        } else {
          onSelect();
        }
      }}
      onMouseEnter={() => canPick && onHover()}
    >
      <div className={`card-inner ${faceUp ? 'is-face-up' : ''}`}>
        {/* Card Back: Ornate vintage maroon pattern */}
        <div className="card-face card-back">
          <div className="card-back-border">
            <div className="card-back-pattern">
              <div className="card-back-medallion">
                <svg viewBox="0 0 40 40" className="medallion-svg">
                  <polygon points="20,4 24,16 36,20 24,24 20,36 16,24 4,20 16,16" fill="none" stroke="currentColor" strokeWidth="1.5" />
                  <circle cx="20" cy="20" r="5" fill="none" stroke="currentColor" strokeWidth="1.2" />
                </svg>
              </div>
            </div>
          </div>
        </div>

        {/* Card Front: Queen of Hearts or Black Joker */}
        <div className="card-face card-front">
          {type === 'queen' ? <QueenOfHeartsArt /> : <BlackJokerArt />}
        </div>
      </div>

      {/* Keycap hints under focused card */}
      {canPick && isFocused && (
        <div className="keycap-hints" aria-hidden="true">
          <span className="keycap">←</span>
          <span className="keycap keycap-e">E</span>
          <span className="keycap">→</span>
        </div>
      )}
    </div>
  );
};

const QueenOfHeartsArt: React.FC = () => (
  <div className="card-art queen-art">
    <div className="corner top-left">
      <span className="rank">Q</span>
      <span className="suit">♥</span>
    </div>
    <div className="center-emblem">
      <svg viewBox="0 0 100 130" className="court-svg">
        <rect x="8" y="8" width="84" height="114" rx="4" fill="none" stroke="#b91c1c" strokeWidth="2" />
        {/* Crown */}
        <path d="M26 48 L32 28 L43 39 L50 22 L57 39 L68 28 L74 48 Z" fill="#d97706" stroke="#78350f" strokeWidth="1.8" />
        <circle cx="32" cy="26" r="2.5" fill="#dc2626" />
        <circle cx="50" cy="20" r="3" fill="#dc2626" />
        <circle cx="68" cy="26" r="2.5" fill="#dc2626" />
        {/* Center Heart */}
        <path
          d="M50 96 C50 96 24 78 24 62 C24 53 31 47 39 47 C44 47 48 50 50 54 C52 50 56 47 61 47 C69 47 76 53 76 62 C76 78 50 96 50 96 Z"
          fill="#dc2626"
          stroke="#7f1d1d"
          strokeWidth="2"
        />
        <text x="50" y="74" textAnchor="middle" fill="#fef2f2" fontSize="18" fontWeight="bold" fontFamily="serif">
          Q
        </text>
      </svg>
    </div>
    <div className="corner bottom-right">
      <span className="rank">Q</span>
      <span className="suit">♥</span>
    </div>
  </div>
);

const BlackJokerArt: React.FC = () => (
  <div className="card-art joker-art">
    <div className="corner top-left">
      <span className="rank">J</span>
      <span className="suit">★</span>
    </div>
    <div className="center-emblem">
      <svg viewBox="0 0 100 130" className="court-svg">
        <rect x="8" y="8" width="84" height="114" rx="4" fill="none" stroke="#1f2937" strokeWidth="2" />
        {/* Jester Hat */}
        <path
          d="M25 60 C22 40 34 26 44 38 C46 24 54 24 56 38 C66 26 78 40 75 60 Z"
          fill="#111827"
          stroke="#374151"
          strokeWidth="2"
        />
        <circle cx="25" cy="36" r="3.5" fill="#4b5563" />
        <circle cx="50" cy="23" r="4" fill="#4b5563" />
        <circle cx="75" cy="36" r="3.5" fill="#4b5563" />
        {/* Jester Collar & Spade/Star */}
        <path d="M28 64 L50 76 L72 64 L64 82 L50 76 L36 82 Z" fill="#1f2937" />
        <text x="50" y="106" textAnchor="middle" fill="#111827" fontSize="13" fontWeight="bold" letterSpacing="1.5" fontFamily="serif">
          JOKER
        </text>
      </svg>
    </div>
    <div className="corner bottom-right">
      <span className="rank">J</span>
      <span className="suit">★</span>
    </div>
  </div>
);
