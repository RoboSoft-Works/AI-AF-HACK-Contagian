/** Green (0) to red (1). */
export const scoreColor = (score: number) => `hsl(${Math.round(120 * (1 - score))} 70% 55%)`

export const SERIES = ['#329dd2', '#ff4c2b', '#b78cff', '#5ddc8c', '#ff6b8b', '#f2d14b', '#46d6c4', '#c0c8d2']
