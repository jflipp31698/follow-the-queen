export type AchievementId =
  | 'first_win'
  | 'hot_streak'
  | 'unstoppable'
  | 'ten_spot'
  | 'high_roller'
  | 'power_player';

export interface Achievement {
  id: AchievementId;
  title: string;
  description: string;
  icon: string;
}

export const ACHIEVEMENTS: Achievement[] = [
  {
    id: 'first_win',
    title: 'First Win',
    description: 'Win your first round.',
    icon: '🃏',
  },
  {
    id: 'hot_streak',
    title: 'Hot Streak',
    description: 'Reach a 3-win streak.',
    icon: '🔥',
  },
  {
    id: 'unstoppable',
    title: 'Unstoppable',
    description: 'Reach a 5-win streak.',
    icon: '⚡',
  },
  {
    id: 'ten_spot',
    title: 'First $10',
    description: 'Reach $10 banked money.',
    icon: '💵',
  },
  {
    id: 'high_roller',
    title: 'High Roller',
    description: 'Reach $100+ banked money.',
    icon: '💎',
  },
  {
    id: 'power_player',
    title: 'Power Player',
    description: 'Claim your first 3-streak Power-Up.',
    icon: '🛡️',
  },
];

export const ACHIEVEMENTS_STORAGE_KEY = 'ftq_achievements';

export function loadUnlockedAchievements(): AchievementId[] {
  try {
    const raw = localStorage.getItem(ACHIEVEMENTS_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}
