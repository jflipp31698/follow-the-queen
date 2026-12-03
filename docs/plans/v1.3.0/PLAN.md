# Follow the Queen — v1.3.0 Plan (Implement Apple and Android Friendly Design)

## Root Cause (iPhone Bug)
- `src/index.css` set `height: 100%; overflow: hidden;` on `html, body, #root`, which blocked vertical scrolling on iPhone Safari and clipped the **Achievements** button below the fold.
- Fixed-corner `position: absolute` HUD bars collided horizontally on narrow phones (`375px–430px` wide) during **Million Dollar Run**.

## Changes

### 1. Viewport, Scrolling & Safe Areas (`index.html`, `src/index.css`)
- Updated `index.html` viewport to `width=device-width, initial-scale=1.0, viewport-fit=cover` and `<title>` to `Follow the Queen`.
- Replaced `height: 100%; overflow: hidden;` with `min-height: 100dvh; overflow-x: hidden; overflow-y: auto;`.
- Added `touch-action: manipulation` and `-webkit-tap-highlight-color: transparent`.

### 2. Responsive Title Screen (`src/App.css`)
- Scaled down `.title-logo`, `.title-queen-art` (`160px–180px` on small screens), and button padding on mobile (`max-width: 600px` and `max-height: 760px`) so all Title Screen elements fit cleanly inside `100dvh` while keeping vertical scroll as a safety net.
- Removed the border around `.title-queen-art` so it blends cleanly into the dark background.

### 3. Responsive Flex HUD (`src/App.tsx`, `src/App.css`)
- Replaced fixed overlapping top-left / top-right corners with a responsive flex HUD bar respecting `env(safe-area-inset-top)` and `env(safe-area-inset-bottom)` that wraps neatly into 2 compact rows on narrow phones.

### 4. Mobile-Friendly Modals (`src/App.css`)
- Constrained `.menu-panel` and `.achievements-panel` to `max-height: 85dvh` and `width: min(92vw, 420px)` with smooth touch scrolling.
