// Site-wide choices that are not data. Documented in v3/docs/DESIGN.md.
export const site = {
  name: 'OurCityHealth',
  /** The score starts where the news record starts. */
  scoreWindowStart: '2015-01',
  /** Standard deviations a line may travel above or below the stave before it is clipped. */
  staveClamp: 3.3,
  /** A change smaller than this share of the earlier value reads as "about the same". */
  steadyBand: 0.05,
};

/** Issue order and names. Mirrors v3/pipeline/config/issues.yml, which is the source. */
export const issues = [
  { id: 'safety', name: 'Safety', about: 'safety' },
  { id: 'economy', name: 'Economy', about: 'the economy' },
  { id: 'housing', name: 'Housing', about: 'housing' },
  { id: 'transport', name: 'Transport', about: 'transport' },
  { id: 'environment', name: 'Environment', about: 'the environment' },
  { id: 'health', name: 'Health', about: 'health' },
  { id: 'education', name: 'Education', about: 'education' },
  { id: 'cost_of_living', name: 'Cost of living', about: 'the cost of living' },
  { id: 'governance', name: 'Governance', about: 'governance' },
] as const;

export type IssueId = (typeof issues)[number]['id'];
