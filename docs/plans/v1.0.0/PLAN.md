# Follow the Queen — Game Plan (v1.0.0)

## 1. Concept
**Follow the Queen** is a fast-paced visual tracking web game inspired by classic Three-Card Monte ("Find the Lady"). The player watches the **Queen of Hearts** among **two black Jokers** as they are shuffled across the table, then must pick the Queen's final position.

## 2. Core Gameplay Loop
1. **Title Screen**: Displays the **Follow the Queen** logo, custom running Queen artwork, **Best Bankroll (`$`)** and **Highest Streak (`🔥`)** stats, and a **Start Game** button (`E` / `Enter` / `Space` or click).
2. **Bankroll & Entry**: Every new game starts with **\$1**. Starting a fresh round (`Bet $1` / `Play Again`) subtracts **\$1** from the player's banked money.
3. **Reveal**: All 3 cards are shown face-up in their current positions briefly so the player can spot the Queen of Hearts.
4. **Flip & Shuffle**: All three cards flip face-down and perform pure 2-card swaps using smooth, readable arcs with a faint dealer shadow cue.
5. **Pick**: The player selects the card they believe is the Queen:
   - **Desktop**: Mouse hover/click or keyboard (`←` / `→` / `A` / `D` to focus, `E` / `Enter` / `Space` to pick).
   - **Touch / Mobile**: First tap focuses and scales the card; second tap confirms the pick (keyboard keycap hints are hidden on coarse-pointer devices).
6. **Suspense Reveal & Result**:
   - The picked card flips first for a **0.4s** suspense pause, followed by the remaining two cards.
   - **Correct**: Current streak increments, the pot doubles (`$1 → $2 → $4 → $8…`), and two buttons appear:
     - **Double or Nothing (`E` / `Enter`)**: Risk the current pot on the next, faster round.
     - **Keep Winnings (`Q` / `Esc`)**: Bank the current pot into total money and start a fresh \$1 round.
   - **Incorrect**: Current streak resets to `0`. If banked money is `\$0` or below, a **"Busted! Out of money."** overlay appears for **3 seconds** before returning to the Title Screen.

## 3. Difficulty & Variety
- **Fixed Card Count**: Always 3 cards (1 Queen of Hearts, 2 black Jokers).
- **Speed & Swap Count**: Pure 2-card swaps; both swap speed and swap count increase with each consecutive Double-or-Nothing round.

## 4. Visuals, UI & Audio
- **Aesthetic**: Dark, moody, gritty textured tabletop background.
- **In-Game HUD**:
  - **Top-Left**: **Menu** button (`P` / `Esc`) opening a pause overlay (**Resume**, **Sound: On / Off**, **Return to Title**) that cleanly pauses mid-shuffle animations.
  - **Top-Right** (in-game only): Current **Win Streak (`🔥`)** starting at `0`, and **Banked Money** (`$` in green, numerals in white).
- **Audio**: Synthesized Web Audio API sound effects (card flips, swaps, win, lose, cash-out—no external audio assets required).

## 5. Tech Stack
- **Frontend**: React + Vite + TypeScript.
- **Persistence**: `localStorage` for **Best Bankroll** and **Highest Streak**.
- **Version Control**: Git + GitHub (`jflipp31698/follow-the-queen`).
