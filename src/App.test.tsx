import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import '@testing-library/jest-dom/vitest';
import { render, screen, fireEvent, act } from '@testing-library/react';
import { App } from './App';
import { ACHIEVEMENTS_STORAGE_KEY } from './game/achievements';

async function advanceUntilPick(container: HTMLElement) {
  for (let i = 0; i < 40; i++) {
    if (container.querySelector('.card-slot.can-pick')) return;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(500);
    });
  }
  throw new Error('Timed out waiting for cards to enter pick phase');
}

async function pickCard(container: HTMLElement, type: 'queen' | 'joker') {
  const selector = type === 'queen' ? '.queen-art' : '.joker-art';
  const slots = Array.from(container.querySelectorAll('.card-slot.can-pick'));
  const target = slots.find((slot) => slot.querySelector(selector));
  if (!target) {
    throw new Error(`Could not find pickable ${type} card`);
  }
  fireEvent.click(target);
  await act(async () => {
    await vi.advanceTimersByTimeAsync(600);
  });
}

describe('Follow the Queen v1.2.0', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('renders Title Screen with HUD hidden and working Achievements modal', () => {
    render(<App />);

    expect(screen.getByRole('heading', { name: 'Follow the Queen' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Classic/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Million Dollar Run/i })).toBeInTheDocument();
    expect(screen.queryByLabelText(/Banked money/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Achievements/i }));
    expect(screen.getByRole('dialog', { name: 'Achievements' })).toBeInTheDocument();
    expect(screen.getByText('First Win')).toBeInTheDocument();
    expect(screen.getByText('Power Player')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(screen.queryByRole('dialog', { name: 'Achievements' })).not.toBeInTheDocument();
  });

  it('Classic Mode: handles win ($2 payout), Double or Nothing ($4), and Keep Winnings', async () => {
    const { container } = render(<App />);

    fireEvent.click(screen.getByRole('button', { name: /Classic/i }));
    expect(screen.getByLabelText('Banked money: $1')).toBeInTheDocument();
    expect(screen.queryByLabelText(/Dollars remaining/i)).not.toBeInTheDocument();

    // Round 1: Bet $1 -> bank $0, win pays $2
    fireEvent.click(screen.getByRole('button', { name: /Bet \$1/i }));
    expect(screen.getByLabelText('Banked money: $0')).toBeInTheDocument();

    await advanceUntilPick(container);
    await pickCard(container, 'queen');

    expect(screen.getByRole('heading', { name: 'You won' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Double or Nothing \(\$4\)/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Keep Winnings \(\$2\)/i })).toBeInTheDocument();

    // Double or Nothing -> Round 2 pays $4
    fireEvent.click(screen.getByRole('button', { name: /Double or Nothing/i }));
    await advanceUntilPick(container);
    await pickCard(container, 'queen');

    expect(screen.getByRole('button', { name: /Keep Winnings \(\$4\)/i })).toBeInTheDocument();

    // Keep Winnings -> banks $4 and deducts $1 for next instant round ($3 banked)
    fireEvent.click(screen.getByRole('button', { name: /Keep Winnings/i }));
    expect(screen.getByLabelText('Banked money: $3')).toBeInTheDocument();
  });

  it('Classic Mode: losing at $0 shows 3-second bust overlay and returns to Title Screen', async () => {
    const { container } = render(<App />);

    fireEvent.click(screen.getByRole('button', { name: /Classic/i }));
    fireEvent.click(screen.getByRole('button', { name: /Bet \$1/i }));

    await advanceUntilPick(container);
    await pickCard(container, 'joker');

    expect(screen.getByRole('alert')).toHaveTextContent('Busted! Out of money.');

    // Still on overlay before 3s
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(screen.getByRole('alert')).toBeInTheDocument();

    // Returns to Title Screen after 3s
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1500);
    });
    expect(screen.getByRole('heading', { name: 'Follow the Queen' })).toBeInTheDocument();
  });

  it('Million Dollar Run: bet slider, All-In, Remaining countdown, and 3-streak Second Chance Power-Up', async () => {
    const { container } = render(<App />);

    fireEvent.click(screen.getByRole('button', { name: /Million Dollar Run/i }));
    expect(screen.getByLabelText('Dollars remaining: $1,000,000')).toBeInTheDocument();
    expect(screen.getByText('Remaining:')).toBeInTheDocument();

    // Win Round 1 ($1 -> $2) and Keep Winnings -> returns to betting screen with slider & Remaining: $999,998
    fireEvent.click(screen.getByRole('button', { name: /Bet \$1/i }));
    await advanceUntilPick(container);
    await pickCard(container, 'queen');

    fireEvent.click(screen.getByRole('button', { name: /Keep Winnings \(\$2\)/i }));
    expect(screen.getByLabelText('Banked money: $2')).toBeInTheDocument();
    expect(screen.getByLabelText('Dollars remaining: $999,998')).toBeInTheDocument();
    expect(screen.getByLabelText('Bet amount')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /All-In \(\$2\)/i })).toBeInTheDocument();

    // Go All-In ($2) -> Win #2 (streak 2) -> Double or Nothing -> Win #3 (streak 3 -> Power-Up choice!)
    fireEvent.click(screen.getByRole('button', { name: /All-In \(\$2\)/i }));
    await advanceUntilPick(container);
    await pickCard(container, 'queen');

    fireEvent.click(screen.getByRole('button', { name: /Double or Nothing/i }));
    await advanceUntilPick(container);
    await pickCard(container, 'queen');

    expect(screen.getByRole('heading', { name: /3-Streak! Choose a Power-Up/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Slow-Mo Shuffle/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Second Chance/i })).toBeInTheDocument();

    // Claim Second Chance while bankedMoney was $0 (All-In safety floor gives $1)
    fireEvent.click(screen.getByRole('button', { name: /Second Chance/i }));
    expect(screen.getByLabelText('Banked money: $1')).toBeInTheDocument();
    expect(screen.getByTitle('Active Power-Up')).toHaveTextContent('2nd Chance');

    // Start next round, pick Joker -> Second Chance saves the round!
    fireEvent.click(screen.getByRole('button', { name: /Bet \$1/i }));
    await advanceUntilPick(container);
    await pickCard(container, 'joker');

    expect(screen.getByText(/Second Chance! Pick again/i)).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();

    // Now pick the Queen to win!
    await pickCard(container, 'queen');
    expect(screen.getByRole('heading', { name: 'You won' })).toBeInTheDocument();

    // Verify Achievements persisted in localStorage
    const saved = JSON.parse(localStorage.getItem(ACHIEVEMENTS_STORAGE_KEY) || '[]');
    expect(saved).toContain('first_win');
    expect(saved).toContain('hot_streak');
    expect(saved).toContain('power_player');
  });
});
