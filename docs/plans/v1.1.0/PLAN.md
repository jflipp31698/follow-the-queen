# Follow the Queen — v1.1.0 Feature Plan

## 1. Two Game Modes (Title Screen)
Replace the single **Start Game** button on the Title Screen with two mode options:
- **Classic**: The exact `v1.0.1` experience—pure Double or Nothing with no Streak Power-Ups and no Million Dollar counter.
- **Million Dollar Run**: Features **3-Streak Power-Ups** and the **\$1,000,000** goal counter.

## 2. Million Dollar Run Features
- **Dollars Remaining Counter (Top-Right HUD)**:
  - Positioned in the top-right HUD to the **right** of the streak (`🔥`) and bank (`$`) counters.
  - Starts at **\$1,000,000** at the beginning of a run and subtracts each dollar earned during the run (e.g., banking \$4 reduces remaining to \$999,996). Reaching `\$0` completes the Million Dollar Run!
- **3-Streak Power-Ups (Million Dollar Run Only)**:
  - **Trigger**: Every 3rd consecutive win (`currentStreak % 3 === 0`).
  - **Trade-Off**: Instead of the normal win screen, the player trades their current pot for a choice of **1 of 2 Power-Ups**, and the next round starts with a fresh **\$1** pot while keeping their streak alive:
    - **Slow-Mo Shuffle**: Next round shuffles 50% slower.
    - **Second Chance**: Survive 1 wrong pick without losing the pot.
  - **HUD**: Display an active Power-Up badge when armed.

## 3. Achievements & Milestones
- **Persistence**: Saved in `localStorage` (`ftq_achievements`).
- **Milestones**:
  - **First Win**: Win your first round.
  - **Hot Streak**: Reach a 3-win streak.
  - **Unstoppable**: Reach a 5-win streak.
  - **First \$10**: Reach \$10 banked money.
  - **High Roller**: Reach \$100+ banked money.
  - **Power Player**: Claim your first 3-streak Power-Up.
- **UI & Notifications**:
  - Subtle in-game toast notification when an achievement unlocks.
  - **Achievements** button and modal on both the Title Screen and Pause Menu.

## 4. Release & Deployment
- Bump `package.json` and `package-lock.json` to `1.1.0`, update `PLAN.md` and `README.md`.
- Build, commit (`feat: add Classic and Million Dollar Run modes (v1.1.0)`), tag `v1.1.0`, and push to `main` (auto-deploying to GitHub Pages).
