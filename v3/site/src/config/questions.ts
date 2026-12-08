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
