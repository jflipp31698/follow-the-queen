# Follow the Queen — v1.2.0 Feature Plan

## 1. Million Dollar Run Bet Slider & All-In
- **Betting Controls (Million Dollar Run Only)**:
  - On the pre-round betting screen (`idle`), display a slider from **\$1** up to the player's full **banked balance**, paired with a quick **All-In** button and **Bet \$X** button.
  - Clicking **Keep Winnings**, **Play Again**, or claiming a **3-Streak Power-Up** in Million Dollar Run returns to the betting screen so the player can choose their next wager (while keeping armed Power-Ups and active streak intact).
  - **Classic** mode remains unchanged (instant \$1 rounds).
- **HUD Label Polish**: Update the Million Dollar Run HUD label from `Left` to `Remaining:`.

## 2. Celebratory \$1,000,000 Victory Screen
- Triggered upon cashing out (**Keep Winnings**) when `Remaining:` reaches **\$0**.
- Displays a celebratory gold victory screen with an animated confetti burst and a **Return to Title** button.

## 3. Release & Deployment
- Bump `package.json` and `package-lock.json` to `1.2.0`, update `README.md`.
- Build, commit (`feat: add bet slider, All-In, and victory confetti for Million Dollar Run (v1.2.0)`), tag `v1.2.0`, and push to `main` (auto-deploying to GitHub Pages).
