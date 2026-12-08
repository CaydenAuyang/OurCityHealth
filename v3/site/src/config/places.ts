// Places in the city list that are parts of another listed city, not cities. Until the place list
// is corrected (the official data thread owns it), they are left out of every ranking, so a list
// of cities never shows a borough beside the city it belongs to.
export const partOf: Record<string, string> = {
  brooklyn: 'new-york',
  manhattan: 'new-york',
  queens: 'new-york',
  'the-bronx': 'new-york',
  'staten-island': 'new-york',
};
