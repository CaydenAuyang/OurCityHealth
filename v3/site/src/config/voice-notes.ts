// "What this can and can't tell you", for each voice on an issue page (Cayden, 2026-12-09: the
// site informs and educates; it makes no claim). Written by hand, with no digits: every figure
// beside these words (an area, a lag, a count of outlets) comes from the data files and is traced.
//
// Official notes are written for each measure, by the indicator's short title as stored. News and
// search notes are written for each issue. Each note is about this measure or this issue, never a
// line that would read the same on every page. lib/voice-notes.ts adds the parts that come from
// the data: the area the figure covers, how late it comes out, the outlets and the search terms.

export interface OfficialNote {
  /** What the figure counts, and how, in a sentence. */
  can: string;
  /** What it leaves out or cannot show, for this measure. */
  cant: string;
  /** How the measure reads inside a sentence about the lines ("the unemployment rate fell"). */
  phrase: string;
}

export const officialNotes: Record<string, OfficialNote> = {
  'Unemployment rate': {
    can: 'The share of people in work or looking for work who have no job.',
    cant: 'It leaves out people who have stopped looking and people working fewer hours than they want, and it says nothing about pay or the kind of work on offer.',
    phrase: 'the unemployment rate',
  },
  'Murders and violent deaths': {
    can: 'How many murders and violent deaths were recorded in a year.',
    cant: 'These are rare events, so a handful of cases can move a year. It is a count, not a rate, so a growing city can record more without becoming less safe, and it says nothing about everyday crime.',
    phrase: 'murders and violent deaths',
  },
  'Road deaths per 10,000 people': {
    can: 'How many people were killed on the roads, for the size of the population.',
    cant: 'Deaths are rare, so one bad crash can move a year. Serious injuries are left out, and it says nothing about how far people travel or how.',
    phrase: 'road deaths',
  },
  'Nitrogen dioxide (NO2)': {
    can: 'The yearly average of nitrogen dioxide, a pollutant that comes mostly from traffic, at the city’s monitors.',
    cant: 'It is one pollutant of several and an average over the year, so it hides the worst days, and air beside a busy road can be far worse than the average.',
    phrase: 'nitrogen dioxide pollution',
  },
  'Average rent per square meter': {
    can: 'What it costs to rent a home, per square metre, across the city.',
    cant: 'It averages old and new lets, so it moves slowly and says little about what a new tenant is asked today, or about people who cannot find a home at all.',
    phrase: 'average rents',
  },
  'Air quality index (median day)': {
    can: 'How clean the air was on a typical day of the year, with several pollutants combined into one index.',
    cant: 'A typical day hides the worst ones, such as smoke from wildfires, and the index does not say which pollutant moved.',
    phrase: 'the air quality index',
  },
  'Without health insurance': {
    can: 'The share of residents with no health insurance, from a large yearly survey.',
    cant: 'Being insured is not the same as getting care: it says nothing about cost, waiting or how healthy people are.',
    phrase: 'the share without health insurance',
  },
  'Violent crime': {
    can: 'How many murders, rapes, robberies and aggravated assaults the police recorded each month.',
    cant: 'Many violent crimes are never reported to the police, and reporting habits change, so a fall in the count is not always a fall in crime.',
    phrase: 'recorded violent crime',
  },
  'Commute time': {
    can: 'How long the average trip to work takes, one way.',
    cant: 'People who work from home are left out, and it says nothing about cost, crowding or how reliable the trip is.',
    phrase: 'commute times',
  },
  'Early school leavers': {
    can: 'The share of young adults who left school early and are not in education or training.',
    cant: 'It says nothing about how well pupils learn, and a small age group can make one city’s figure jump from year to year.',
    phrase: 'the share of early school leavers',
  },
  'Median rent': {
    can: 'What the middle renting household pays each month, utilities included.',
    cant: 'It covers people already renting, many on older leases, so it lags what new tenants are asked, and it says nothing about people without a home.',
    phrase: 'the median rent',
  },
  'Consumer prices': {
    can: 'How fast the prices of everyday goods and services rose over a year, leaving out shelter: rent and the cost of owning a home.',
    cant: 'It follows an average basket: a household that spends more on food, fuel or care can feel a different rise, and it says nothing about whether pay kept up.',
    phrase: 'price rises',
  },
  Rents: {
    can: 'How fast rents rose over a year, across tenancies old and new.',
    cant: 'Most tenants are on existing leases, so it lags the rents new tenants are asked, and it says nothing about who cannot find a place.',
    phrase: 'rent rises',
  },
  'Life expectancy at birth': {
    can: 'How long a baby born that year would live if that year’s death rates held for life.',
    cant: 'It summarises death rates, not how well people live, and one figure for the city hides wide gaps between neighbourhoods and groups.',
    phrase: 'life expectancy',
  },
  'Private rent index': {
    can: 'How rents for private homes moved, against a fixed starting point.',
    cant: 'It follows the homes the publisher samples, so it says nothing about people who cannot find a place at all.',
    phrase: 'private rent rises',
  },
  'Consumer prices excluding housing': {
    can: 'How fast prices other than housing rose over a year.',
    cant: 'It leaves out rent, the largest cost for many households, and an average basket can differ from what any one household buys.',
    phrase: 'price rises',
  },
  'HKDSE core subjects at 3322 or better': {
    can: 'The share of school candidates who reached the general entry level for a university degree.',
    cant: 'It is one exam threshold. It says nothing about other skills or about life at school, and the subjects behind it changed recently.',
    phrase: 'the share reaching the university entry level',
  },
  'NO2 and PM10 air pollution': {
    can: 'The monthly level of two pollutants at general monitoring stations that have run throughout.',
    cant: 'Roadside stations are left out, so it understates what people breathe on busy streets.',
    phrase: 'air pollution',
  },
  'Specialist outpatient waiting time': {
    can: 'How long new stable patients typically wait for a first appointment with a specialist in public hospitals.',
    cant: 'Urgent cases, private care and people never referred are left out, and each figure covers a whole year, so it reacts slowly.',
    phrase: 'waiting times',
  },
  'Reported crime': {
    can: 'How many crimes were reported to the police in a year.',
    cant: 'Crime nobody reports is missing, and the recent rise is mostly online fraud, a different kind of harm from street crime.',
    phrase: 'reported crime',
  },
  'Fatal and serious road accidents': {
    can: 'How many road accidents killed or seriously injured someone each month.',
    cant: 'How accidents are graded seems to have changed recently, so the latest fall needs care, and it says nothing about how much traffic there was.',
    phrase: 'serious road accidents',
  },
  'Consumer price inflation (UK)': {
    can: 'How fast prices rose over a year, for the country as a whole.',
    cant: 'No price index exists for London alone, so it cannot show whether prices in the city rose faster or slower than elsewhere.',
    phrase: 'price rises',
  },
  'Attainment 8 average score': {
    can: 'The average exam score of pupils finishing compulsory school in state schools.',
    cant: 'An average hides gaps between schools and groups of pupils, and changes in how exams are graded can move it without any change in learning.',
    phrase: 'average exam scores',
  },
  'NO2 air pollution': {
    can: 'Nitrogen dioxide measured hour by hour at two long-running monitoring sites.',
    cant: 'Two sites, one beside a very busy road, stand in for the whole city, so the level is not what most people breathe.',
    phrase: 'nitrogen dioxide pollution',
  },
  'Waiting list under 18 weeks': {
    can: 'The share of patients on the hospital waiting list who have waited less than the target time.',
    cant: 'It says nothing about people who were never referred or about how ill those waiting are.',
    phrase: 'the share seen within the target time',
  },
  'Recorded crime': {
    can: 'How many offences the police recorded each month.',
    cant: 'Crime nobody reports is missing, recording practice changes over time, and the City of London, which has its own police force, is not included.',
    phrase: 'recorded crime',
  },
  'Killed or seriously injured on roads': {
    can: 'How many people were killed or seriously injured on the roads each month, adjusted so that years recorded in different ways can be compared.',
    cant: 'Part of the series is the government’s own estimate of what older records would have shown, and figures arrive a year at a time.',
    phrase: 'road deaths and serious injuries',
  },
  'Consumer prices excluding shelter': {
    can: 'How fast prices other than shelter (rent and the cost of owning a home) rose over a year.',
    cant: 'It leaves out shelter, the largest cost for most households, and an average basket can differ from what any one household buys.',
    phrase: 'price rises',
  },
  'Four-year graduation rate': {
    can: 'The share of an entering high school class that graduated within four years.',
    cant: 'Graduating is not the same as being ready for what comes next, and the rules changed during the pandemic, when most exams were waived.',
    phrase: 'the graduation rate',
  },
  'PM2.5 air pollution': {
    can: 'The monthly level of fine particles, the pollutant most often linked to harm to health, averaged across the boroughs.',
    cant: 'Monitors are few and some sample only on certain days, and smoke from fires far away can lift a month without anything changing in the city.',
    phrase: 'fine-particle pollution',
  },
  'Deaths from all causes': {
    can: 'How many people died in the city each month, from any cause.',
    cant: 'It is a count, not a rate, so it moves with the size and age of the population, and it says nothing about what people died of.',
    phrase: 'deaths',
  },
  'People in city shelters': {
    can: 'How many people slept in the city’s main shelter system on an average night.',
    cant: 'People sleeping on the street or in shelters run by other agencies are missing, and the count follows shelter space and policy as well as need.',
    phrase: 'the shelter count',
  },
  'Felony complaints': {
    can: 'How many felony complaints the police recorded each month.',
    cant: 'Crime nobody reports is missing, and a change in policing or in how people report can move the count without a change in crime.',
    phrase: 'felony complaints',
  },
  'Subway on-time performance': {
    can: 'The share of weekday trains that reached the end of the line on time.',
    cant: 'It says nothing about crowding, weekends or the wait between trains, and a new timetable can move it on its own.',
    phrase: 'on-time performance',
  },
};

/**
 * Notes by indicator id, for a short title that names different measures in different places.
 * "Private rent index" is Hong Kong's RVD index and London's ONS index: what each leaves out
 * differs, and a note about subdivided flats would be wrong on London's page.
 */
export const officialNotesById: Record<string, OfficialNote> = {
  hk_housing_main: {
    can: 'How rents for private flats moved, against a fixed starting point.',
    cant: 'Subdivided flats, where many low-income households live, are left out, so it says little about the cheapest end of the market.',
    phrase: 'private rent rises',
  },
  london_housing_main: {
    can: 'How private rents moved, against a fixed starting point.',
    cant: 'It covers tenancies already running as well as new lets, so it lags what new tenants are asked, and two indexes with different methods are joined, the older one smoother than the current one.',
    phrase: 'private rent rises',
  },
};

export interface AttentionNote {
  can: string;
  cant: string;
}

/** News: what editors find worth a story, issue by issue. */
export const newsNotes: Record<string, AttentionNote> = {
  safety: {
    can: 'How much of the local news was about crime and safety, and when that share rose or fell.',
    cant: 'Editors favour the unusual and the violent: one shocking case can fill the pages for weeks, while a slow change in everyday crime goes unreported.',
  },
  economy: {
    can: 'How much local coverage went to jobs, business and the city’s economy.',
    cant: 'Coverage follows announcements, closures and national news as much as conditions in the city, so it can rise when little changed locally.',
  },
  housing: {
    can: 'How much local coverage went to rents, prices, building and homelessness.',
    cant: 'Housing stories gather around new policies, protests and record prices. A steady squeeze that families feel every month can go unreported for long stretches.',
  },
  transport: {
    can: 'How much local coverage went to roads, public transport and getting around.',
    cant: 'Breakdowns, strikes, crashes and big projects make news. Ordinary daily delays and slow improvements mostly do not.',
  },
  environment: {
    can: 'How much local coverage went to air, water, heat, green space and climate.',
    cant: 'Storms, floods and smog days make news; a slow change in average pollution rarely does, and global climate stories can crowd out local ones.',
  },
  health: {
    can: 'How much local coverage went to hospitals, illness and public health.',
    cant: 'Outbreaks and hospital crises fill the pages, while slow changes in how long people live or wait are covered rarely. The pandemic years tower over the rest of this line.',
  },
  education: {
    can: 'How much local coverage went to schools, colleges and universities.',
    cant: 'Results days, strikes and closures make news. How much pupils learn changes slowly and is hard to report.',
  },
  cost_of_living: {
    can: 'How much local coverage went to prices, bills and making ends meet.',
    cant: 'Price stories peak when national inflation figures come out, so this line can follow the country more than the city.',
  },
  governance: {
    can: 'How much local coverage went to city government, elections and public decisions.',
    cant: 'Elections and scandals drive it, and there is no official figure to set it against.',
  },
};

/** Search: worry, curiosity and practical need look the same, issue by issue. */
export const searchNotes: Record<string, AttentionNote> = {
  safety: {
    can: 'How much of the searching on the topics we track went to crime and scams, in the words listed below.',
    cant: 'A rise can be worry after a crime in the news, curiosity about a trial, or a practical need such as checking a neighbourhood before a move. The figure cannot tell these apart.',
  },
  economy: {
    can: 'How much of the searching on the topics we track went to losing work, finding it and getting help, in the words listed below.',
    cant: 'Someone looking for a job, someone who has just lost one and someone reading about a closure all count the same, and seasonal hiring moves it every year.',
  },
  housing: {
    can: 'How much of the searching on the topics we track went to rents, evictions, homelessness and finding a home, in the words listed below.',
    cant: 'People search for rents and homes when they plan to move, for many reasons. A search is not a sign that someone is struggling to pay.',
  },
  transport: {
    can: 'How much of the searching on the topics we track went to traffic, crashes, delays and closures, in the words listed below.',
    cant: 'Searches jump with a strike, a new line or a snowy day, and many are trip planning rather than complaint.',
  },
  environment: {
    can: 'How much of the searching on the topics we track went to air quality and pollution, in the words listed below.',
    cant: 'Searches follow the weather and the headlines: a smoky week or a heatwave lifts them whether or not the year’s average changed.',
  },
  health: {
    can: 'How much of the searching on the topics we track went to emergency care, illness and mental health, in the words listed below.',
    cant: 'People search for symptoms, for a clinic, or because of a news story, so the figure mixes illness, worry and curiosity. The pandemic years tower over the rest.',
  },
  education: {
    can: 'How much of the searching on the topics we track went to trouble at school, such as closures, teacher shortages and strikes, in the words listed below.',
    cant: 'Searches peak around term dates, exams and admissions every year, so the yearly rhythm can be larger than any real change.',
  },
  cost_of_living: {
    can: 'How much of the searching on the topics we track went to inflation and the prices of food, fuel and power, in the words listed below.',
    cant: 'People search for prices and bills when they pay them, when a rise is announced and when inflation is in the news. The figure cannot tell hardship from attention.',
  },
  governance: {
    can: 'How much of the searching on the topics we track went to city leaders, corruption and protest, in the words listed below.',
    cant: 'Elections and scandals drive it, and there is no official figure to set it against.',
  },
};
