// The question each measure answers, for the question pages ("Is crime going up in Chicago?").
// Every question asks whether the measure itself is going up, so "Yes" always means the
// figure rose, whichever way is worse. A question names what is measured, never a cause.
// Keyed by the indicator's short title as stored in v3/data/official. A measure that is not
// listed here gets the plain form in `fallbackQuestion`. Written by hand, checked by the tests:
// no digits (the trace test cannot follow a number in a question), and one question per measure.

export const questions: Record<string, string> = {
  // Safety
  'Murders and violent deaths': 'Are murders and violent deaths going up in {city}?',
  'Violent crime': 'Is violent crime going up in {city}?',
  'Recorded crime': 'Is recorded crime going up in {city}?',
  'Reported crime': 'Is reported crime going up in {city}?',
  'Felony complaints': 'Are felony complaints going up in {city}?',
  // Economy
  'Unemployment rate': 'Is unemployment going up in {city}?',
  // Housing
  'Average rent per square meter': 'Are rents going up in {city}?',
  'Median rent': 'Are rents going up in {city}?',
  Rents: 'Are rents going up in {city}?',
  'Private rent index': 'Are rents going up in {city}?',
  'People in city shelters': 'Are more people staying in city shelters in {city}?',
  // Transport
  'Road deaths per 10,000 people': 'Are road deaths going up in {city}?',
  'Commute time': 'Are commutes getting longer in {city}?',
  'Killed or seriously injured on roads': 'Are more people being killed or badly hurt on the roads in {city}?',
  'Fatal and serious road accidents': 'Are serious road accidents going up in {city}?',
  'Subway on-time performance': 'Are more subway trains running on time in {city}?',
  // Environment
  'Air quality index (median day)': 'Is the air getting worse in {city}?',
  'Nitrogen dioxide (NO2)': 'Is nitrogen dioxide pollution going up in {city}?',
  'NO2 air pollution': 'Is nitrogen dioxide pollution going up in {city}?',
  'NO2 and PM10 air pollution': 'Is air pollution going up in {city}?',
  'PM2.5 air pollution': 'Is fine-particle pollution going up in {city}?',
  // Health
  'Without health insurance': 'Are more people going without health insurance in {city}?',
  'Life expectancy at birth': 'Is life expectancy going up in {city}?',
  'Specialist outpatient waiting time': 'Are waits for a specialist getting longer in {city}?',
  'Deaths from all causes': 'Are more people dying in {city}?',
  // Education
  'Early school leavers': 'Are more young people leaving school early in {city}?',
  'Attainment 8 average score': 'Are exam scores going up in {city}?',
  'HKDSE core subjects at 3322 or better': 'Are exam results going up in {city}?',
  'Four-year graduation rate': 'Are graduation rates going up in {city}?',
  // Cost of living
  'Consumer prices': 'Are prices going up in {city}?',
  'Consumer prices excluding shelter': 'Are prices going up in {city}?',
  'Consumer prices excluding housing': 'Are prices going up in {city}?',
  'Consumer price inflation (UK)': 'Is inflation going up in {city}?',
};

/** A measure with no question written for it yet. Grammatical for any title. */
export const fallbackQuestion = '{title} in {city}: going up or down?';

/**
 * How each measure reads after its figure on a question page, written by hand so the answer is a
 * sentence a person would say ("4.8% of the workforce out of work in 2024") and never a unit string
 * from a data file. No digits: where the words need the stored unit ("per 10,000"), `{unit}` stands
 * for it and keeps its pointer. A measure in parts (life expectancy for women and men) has words
 * per part. The full unit, as published, is under "What this measures" on the same page.
 */
export const phrases: Record<string, string | Record<string, string>> = {
  // Safety
  'Murders and violent deaths': 'murders and violent deaths',
  'Violent crime': 'violent crimes reported to the police a month',
  'Recorded crime': 'crimes recorded by the police a month',
  'Reported crime': 'crimes reported to the police',
  'Felony complaints': 'felony complaints a month',
  // Economy
  'Unemployment rate': 'of the workforce out of work',
  // Housing
  'Average rent per square meter': 'euros a year in rent for each square metre of home',
  'Median rent': 'US dollars a month for a typical rented home',
  'People in city shelters': 'people staying in city shelters',
  // Transport
  'Road deaths per 10,000 people': 'road deaths {unit} people',
  'Commute time': 'minutes on the average trip to work',
  'Killed or seriously injured on roads': 'people killed or seriously hurt on the roads a month',
  'Fatal and serious road accidents': 'fatal or serious road accidents a month',
  'Subway on-time performance': 'of trains on time',
  // Environment
  'Air quality index (median day)': 'on the Air Quality Index on a typical day',
  'Nitrogen dioxide (NO2)': 'micrograms of nitrogen dioxide in each cubic metre of air',
  'NO2 air pollution': 'micrograms of nitrogen dioxide in each cubic metre of air',
  'NO2 and PM10 air pollution': { NO2: 'micrograms of nitrogen dioxide in each cubic metre of air', PM10: 'micrograms of coarse particles in each cubic metre of air' },
  'PM2.5 air pollution': 'micrograms of fine particles in each cubic metre of air',
  // Health
  'Without health insurance': 'of people without health insurance',
  'Life expectancy at birth': { female: 'years for women', male: 'years for men' },
  'Specialist outpatient waiting time': 'weeks of waiting to see a specialist',
  'Deaths from all causes': 'deaths a month from all causes',
  'Waiting list under 18 weeks': 'of patients waiting less than eighteen weeks',
  // Education
  'Early school leavers': 'of young adults who left school early',
  'Attainment 8 average score': 'points on average across eight subjects',
  'HKDSE core subjects at 3322 or better': 'of candidates reaching the university entry level in the core subjects',
  'Four-year graduation rate': 'of students graduating within four years',
  // Cost of living
  'Consumer price inflation (UK)': 'yearly inflation',
};

// How a ranking's first sentence names its measure, by hand, so no unit string is shown raw
// (DECISIONS.md, Thread 8). No digits: a number here could not be traced.
export const rankingWords: Record<string, string> = {
  'Air quality index (median day)': 'The air quality index on a typical day',
  'Average rent per square meter': 'Rent for each square metre of home, in euros a year,',
  'Commute time': 'The average trip to work, in minutes,',
  'Consumer prices': 'How much prices rose',
  'Median rent': 'Monthly rent for a typical rented home, in US dollars,',
  Rents: 'How much rents rose',
  'Road deaths per 10,000 people': 'Road deaths, set against each city’s population,',
  'Unemployment rate': 'The share of the workforce out of work',
  'Without health insurance': 'The share of people with no health insurance',
};
