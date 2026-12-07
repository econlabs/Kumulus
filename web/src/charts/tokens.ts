/**
 * Colours and fonts for the charts, read from tokens.css at run time, so the charts use exactly the app's tokens
 * (ECharts needs real colour strings, not CSS variables).
 */

/** The value of a CSS custom property on :root. */
export function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

/** The tokens the charts use. */
export function chartTokens() {
  return {
    good: token('--good'),
    neutral: token('--neutral'),
    critical: token('--critical'),
    attention: token('--attention'),
    accent: token('--accent'),
    ink: token('--ink'),
    ink2: token('--ink-2'),
    ink3: token('--ink-3'),
    line: token('--line'),
    surface: token('--surface'),
    sans: token('--font-sans'),
  };
}

export type ChartTokens = ReturnType<typeof chartTokens>;
