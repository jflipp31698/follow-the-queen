# Follow the Queen — v1.3.1 UI Refinement Plan

## Scope
Focus strictly on the HUD and Title Screen UI/artwork—keeping playing cards, in-game action buttons, and emoji icons as-is.

## Changes
1. **Compact Hamburger Menu Button**: Replaced the pause icon and `"Menu"` text with a compact icon-only hamburger SVG (`☰`) button (`aria-label="Open menu"`).
2. **Completely Seamless Queen Artwork**: Removed border/shadow and applied `mix-blend-mode: lighten` + soft radial mask to `.title-queen-art` so the running Queen blends seamlessly into the dark tabletop.
3. **Title Screen Polish**:
   - Removed the `[E]` keycap shortcut badge from the Title Screen **Classic** button.
   - Added a compact **Sound On / Off** (`🔊` / `🔇`) toggle button in the upper-right of the Title Screen, synced with the in-game Pause Menu sound toggle.
4. **Unified HUD Geometry & Clean 0-Streak**: Kept emoji icons (`🔥`, `🏆`, `🔒`, `🐢`, `🛡️`, `🔊`, `🔇`, `▶`), unified HUD badge height (`38px` desktop / `34px` mobile), borders, and spacing, and hid the in-game streak badge when `currentStreak === 0`.
