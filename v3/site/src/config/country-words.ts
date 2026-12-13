// Words people type for a country, beside the name the data gives it (the World Bank's names, such
// as "Turkiye" or "Russian Federation"). The footer's city field finds a city by any of them
// (layouts/Base.astro puts them in each city's key; scripts/shell.ts matches them). A word of one or
// two letters (UK, US) matches only as a whole word.
export const COUNTRY_WORDS: Record<string, string[]> = {
  'United States': ['usa', 'us', 'america', 'united states of america'],
  'United Kingdom': ['uk', 'britain', 'great britain'],
  Turkiye: ['turkey'],
  Czechia: ['czech republic'],
  'Russian Federation': ['russia'],
  'Viet Nam': ['vietnam'],
  'United Arab Emirates': ['uae', 'emirates'],
  Netherlands: ['holland'],
  'Hong Kong SAR, China': ['hong kong'],
};
