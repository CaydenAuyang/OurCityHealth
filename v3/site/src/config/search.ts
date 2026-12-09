// Everyday words the site search also matches for each issue, so "new york crime" or "chicago
// jobs" finds the pages whose titles say Safety or Unemployment. Written by hand. A page is found
// when every word typed starts a word in its title, its country or these.
export const everydayWords: Record<string, string> = {
  safety: 'crime crimes police murder murders violence violent safe safest safety dangerous',
  economy: 'jobs job work workers unemployment unemployed employment economy',
  housing: 'rent rents renting house houses property prices homes home housing shelter shelters homeless homelessness',
  transport: 'traffic roads road crashes accidents subway trains buses commute commuting transport transit',
  environment: 'air pollution smog dirty clean environment',
  health: 'health hospital hospitals doctors insurance insured life deaths dying',
  education: 'schools school exams students graduation education',
  cost_of_living: 'prices price inflation cost living expensive',
  governance: 'government politics council mayor governance',
};

// Short and common names people type for a city, beyond its name on the site and its local name
// (which the search reads from the data). Written by hand.
export const cityWords: Record<string, string> = {
  'new-york': 'nyc ny',
  'los-angeles': 'la',
  'san-francisco': 'sf',
  'san-diego': 'sd',
  washington: 'dc',
  'hong-kong': 'hk',
  philadelphia: 'philly',
  'las-vegas': 'vegas',
  'oklahoma-city': 'okc',
  'fort-worth': 'dfw',
  dallas: 'dfw',
  'san-antonio': 'satx',
  indianapolis: 'indy',
  london: 'ldn',
  munich: 'munchen',
  rome: 'roma',
  milan: 'milano',
  naples: 'napoli',
  turin: 'torino',
  genoa: 'genova',
  lisbon: 'lisboa',
  prague: 'praha',
  warsaw: 'warszawa',
  vienna: 'wien',
  copenhagen: 'kobenhavn',
  brussels: 'bruxelles brussel',
  athens: 'athina',
  bucharest: 'bucuresti',
};

/** Words typed that say nothing about which page is meant, dropped unless they are all there is. */
export const quietWords = ['best', 'worst', 'safest', 'city', 'cities', 'in', 'the', 'is', 'are', 'of', 'a', 'an', 'my', 'town', 'what', 'how', 'for', 'and'];
