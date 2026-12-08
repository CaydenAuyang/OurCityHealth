// Everyday words the site search also matches for each issue, so "new york crime" or "chicago
// jobs" finds the pages whose titles say Safety or Unemployment. Written by hand. A page is found
// when every word typed starts a word in its title, its country or these.
export const everydayWords: Record<string, string> = {
  safety: 'crime crimes police murder murders violence violent safe safety',
  economy: 'jobs job work workers unemployment unemployed employment economy',
  housing: 'rent rents renting homes home housing shelter shelters homeless homelessness',
  transport: 'traffic roads road crashes accidents subway trains buses commute commuting transport transit',
  environment: 'air pollution smog dirty clean environment',
  health: 'health hospital hospitals doctors insurance insured life deaths dying',
  education: 'schools school exams students graduation education',
  cost_of_living: 'prices price inflation cost living expensive',
  governance: 'government politics council mayor governance',
};
