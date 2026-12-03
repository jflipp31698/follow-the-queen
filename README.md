# Follow the Queen (v1.3.1)

A fast-paced visual tracking web game inspired by Three-Card Monte. Watch the **Queen of Hearts** among **two black Jokers**, track her through pure 2-card swaps, and risk your pot on **Double or Nothing**—or **Keep Winnings** before you bust.

**Play Live**: https://jflipp31698.github.io/follow-the-queen/

## Game Modes
- **Classic**: Pure Double or Nothing (`$1 → $2 → $4 → $8…`) with escalating shuffle speed.
- **Million Dollar Run**:
  - **\$1,000,000 Goal**: Top-right **Remaining:** counter tracks dollars remaining from `\$1,000,000` as you bank winnings, with a celebratory confetti victory screen at `\$0`.
  - **Bet Slider & All-In**: Wager any amount from `\$1` up to your full banked balance before each round.
  - **3-Streak Power-Ups**: Every 3rd consecutive win lets you trade your current pot for **Slow-Mo Shuffle** (`🐢`) or **Second Chance** (`🛡️`).

## Features
- **Achievements**: 6 persistent milestones saved in `localStorage` with unlock toasts and an **Achievements** modal.
- **Controls**:
  - **Mouse**: Hover and click to pick; click **Double or Nothing** or **Keep Winnings**.
  - **Keyboard**: `←` / `→` (or `A` / `D`) to focus, `E` / `Enter` / `Space` to confirm, `Q` / `Esc` to keep winnings, `P` to pause.
  - **Touch**: First tap focuses/scales the card, second tap confirms.
- **Audio & Persistence**: Synthesized Web Audio API sound effects (toggleable in the Pause Menu) and `localStorage` tracking for **Best Bankroll**, **Highest Streak**, and **Achievements**.

## Plans
Version plans are organized in [docs/plans/](docs/plans/):
- [v1.0.0](docs/plans/v1.0.0/PLAN.md)
- [v1.1.0](docs/plans/v1.1.0/PLAN.md)
- [v1.2.0](docs/plans/v1.2.0/PLAN.md)
- [v1.3.0](docs/plans/v1.3.0/PLAN.md)
- [v1.3.1](docs/plans/v1.3.1/PLAN.md)

## Getting Started
```bash
npm install
npm run dev
```
