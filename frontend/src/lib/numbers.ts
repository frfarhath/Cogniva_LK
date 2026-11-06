export const formatScore = (score: number): string => score.toFixed(3);
export const formatPercent = (ratio: number): string => `${Math.round(ratio * 100)}%`;
