# Follow the Queen — v1.2.0 Test Plan

## Strategy
- **Framework**: Vitest + React Testing Library (`jsdom`) with `vi.useFakeTimers()` for fast, deterministic execution of shuffles, suspense reveals, and the 3-second bust overlay.
- **CI Gate**: `npm test` runs in `.github/workflows/deploy.yml` prior to `npm run build` and GitHub Pages deployment.

## Automated Coverage (`src/App.test.tsx`)
1. **Title Screen & HUD Visibility**
   - Running Queen artwork, **Classic**, **Million Dollar Run**, and **Achievements** buttons render.
   - In-game top-right HUD (`🔥`, `$`, `Remaining:`) is hidden on the Title Screen.
   - Achievements modal opens, lists all 6 milestones, and closes cleanly.
2. **Classic Mode**
   - Starts with `\$1` banked, `🔥 0`, and no `Remaining:` counter or Power-Ups.
   - **Bet \$1** deducts `\$1`; winning pays `\$2`; **Double or Nothing** doubles to `\$4`; **Keep Winnings** banks the pot and starts the next round.
   - Losing at `\$0` banked shows **"Busted! Out of money."** for 3 seconds, then returns to the Title Screen.
3. **Million Dollar Run**
   - Displays `Remaining: \$1,000,000` to the right of `🔥` and `$`.
   - After banking winnings (`bankedMoney > 1`), returns to the betting screen with the bet slider (`\$1` to `bankedMoney`) and **All-In** button; `Remaining:` decreases by the cashed-out pot.
   - Reaching a 3-win streak opens **3-Streak! Choose a Power-Up** (**Slow-Mo Shuffle** / **Second Chance**).
   - **Second Chance** lets the player survive 1 wrong pick without losing the pot.
   - **All-In Safety Floor**: Going All-In on win #3 and claiming a Power-Up preserves at least `\$1` banked.
4. **Achievements & Persistence**
   - Unlocking **First Win**, **Hot Streak**, **Power Player**, and **First \$10** displays the unlock toast and persists unlocked IDs in `localStorage`.
