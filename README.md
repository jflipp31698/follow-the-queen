# Follow the Queen (v1.0.0)

A fast-paced visual tracking web game inspired by Three-Card Monte. Watch the **Queen of Hearts** among **two black Jokers**, track her through pure 2-card swaps, and risk your pot on **Double or Nothing**—or **Keep Winnings** before you bust.

## Features
- **3-Card Setup**: 1 Queen of Hearts and 2 black Jokers with custom SVG card art and vintage maroon card backs.
- **Double or Nothing Economy**: Start each run with **\$1**. Winning doubles your pot (`$1 → $2 → $4 → $8…`) while swap speed and count escalate. Busting at `\$0` shows a 3-second overlay and returns to the Title Screen.
- **Controls**:
  - **Mouse**: Hover and click to pick; click **Double or Nothing** or **Keep Winnings**.
  - **Keyboard**: `←` / `→` (or `A` / `D`) to focus, `E` / `Enter` / `Space` to confirm, `Q` / `Esc` to keep winnings, `P` to pause.
  - **Touch**: First tap focuses/scales the card, second tap confirms.
- **Audio & Persistence**: Synthesized Web Audio API sound effects (toggleable in the Pause Menu) and `localStorage` tracking for **Best Bankroll** and **Highest Streak**.

## Tech Stack
- React + Vite + TypeScript

## Getting Started
```bash
npm install
npm run dev
```
