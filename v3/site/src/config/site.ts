// Site-wide choices that are not data. Documented in v3/docs/DESIGN.md.
export const site = {
  name: 'OurCityHealth',
  /** The score starts where the news record starts. */
  scoreWindowStart: '2015-01',
  /** Standard deviations a line may travel above or below the middle line before the whole line is drawn at a smaller scale to fit. */
  staveClamp: 3.3,
  /** A change smaller than this share of the earlier value reads as "about the same". */
  steadyBand: 0.05,
  /**
   * Checks that are already decided. While the other publishing checks are still being
   * calibrated, a voice that passes its data-quality check is drawn and marked as having
   * checks open. A voice that fails one of these is not drawn, because the answer will
   * not change (Cayden, 2026-12-07): the search area must be the city or a named metro
   * area, and the share of stories about the city is not lowered to let a city pass.
   *
   * News goes further: its checks are final as a whole (methods.json gates.news.frozen), so
   * lib/data.ts hides any news line that is not published, whichever check it failed.
   */
  decidedChecks: ['area', 'about_city'],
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
