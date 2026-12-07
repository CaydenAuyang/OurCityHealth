// Site-wide choices that are not data. Documented in v3/docs/DESIGN.md.
export const site = {
  name: 'OurCityHealth',
  /** The score starts where the news record starts. */
  scoreWindowStart: '2015-01',
  /** Standard deviations a line may travel above or below the middle line before it is clipped. */
  staveClamp: 3.3,
  /** A change smaller than this share of the earlier value reads as "about the same". */
  steadyBand: 0.05,
};

/** How each issue reads inside a sentence. The issue list itself comes from v3/data/methods.json. */
export const issueAbout: Record<string, string> = {
  safety: 'safety',
  economy: 'the economy',
  housing: 'housing',
  transport: 'transport',
  environment: 'the environment',
  health: 'health',
  education: 'education',
  cost_of_living: 'the cost of living',
  governance: 'governance',
};
