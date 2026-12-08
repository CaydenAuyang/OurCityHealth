// "Keep in mind" on a question page, in plain words. Each entry is matched to the source's own
// caveat by how that caveat begins, and says what a reader needs to know about the figure, not
// how the pipeline built it. Written by hand, with no digits: where a year matters, the words name
// the period instead. The source's caveat as stored stays on the issue page, under Sources.

export const plainNotes: [prefix: string, note: string][] = [
  ['Covers the metro area. The index combines', 'This covers the whole metro area. The index mixes several pollutants, so a change can come from any of them, and a wildfire summer can lift a single year.'],
  ['Three sources stand behind', 'The newest year is provisional. The way scores were counted changed early in the series, so the first years are not directly comparable with the rest.'],
  ["Cities report in different years and some years are missing. Eurostat's 'greater city'", 'Cities report in different years and some years are missing. This figure covers the wider city area that Eurostat calls the greater city, not only the city itself.'],
  ['Cities report in different years', 'Cities report in different years and some years are missing. The definition is the same across Europe, but each country collects the figures its own way.'],
  ['Survey estimate with a margin of error. From', 'This is a survey estimate with a margin of error. Since the pandemic many more people work from home and are left out, so the years before and after are marked as a break. The pandemic year has no figure.'],
  ['UK-wide, not London', 'This is the rate for the whole of the UK: no price index exists for London alone. It includes some rent.'],
  ['Covers the whole metro area, not only the city. BLS prices this area every other month', 'This covers the whole metro area, not only the city. Prices here are collected every other month, so half the months have no figure.'],
  ['Covers the whole metro area', 'This covers the whole metro area, not only the city.'],
  ['Starts October', 'The series is built from rounded figures, so small changes in the yearly rate are within rounding. Housing costs, and the one-off rent relief that sits in them, are left out.'],
  ['Metro area, not the five boroughs', 'This covers the whole metro area, not only the five boroughs. One month in the past year was not published, so it cannot be compared with the year before.'],
  ['Starts 2020', 'Deaths are counted where they happened, not where the person lived. The most recent months are incomplete and rise as certificates arrive. The series starts during the pandemic.'],
  ['Starts in', 'Serious accidents fall steeply in recent years while slight accidents rise, which looks like a change in how accidents are graded. Read the recent fall with care.'],
  ['Reported crime only. All felony complaints', 'These are complaints of all felonies reported to the police, not only the major ones, so the count is higher than the city’s headline crime figures. The latest months are preliminary.'],
  ['Better when higher. State cohort method', 'This is the June rate, which leaves out students who graduate over the summer, so it runs a little under the rate the city usually quotes. During the pandemic most exams were waived. Charter schools are not included.'],
  ['HKEAA calls this', 'This is the minimum level for a first degree. The subjects behind it changed recently, so the newest years are not directly comparable with the ones before.'],
  ['Starts 2004 because', 'The police changed how they record injuries partway through the series. The earlier years are the government’s estimate of what the new way would have shown. A full year is published once a year, so the newest figure lags.'],
  ['Single-year values for one area', 'A single year for one area moves with chance as well as with health. The newest year is provisional.'],
  ['Survey estimate with a margin of error; gross rent', 'This is a survey estimate with a margin of error. Rent includes utilities the renter pays and is not adjusted for inflation. The pandemic year has no figure.'],
  ['Two sites stand in for the city', 'Two monitoring sites stand in for the city. The newest months may still be checked and revised.'],
  ['Station monthly averages come rounded', 'Station figures are published rounded to whole micrograms. Roadside stations are left out. The newest published month is several months old.'],
  ['Monitors open, close and change method', 'Monitors open, close and change over time, so the number behind a month varies. Months with too few days measured are left out. The newest year is provisional.'],
  ['Three files joined. The Coalition total', 'Earlier years come from a wider count than later years, so the two parts of the line are not directly comparable. Recent years leave out shelters run by other agencies.'],
  ['Leaves out subdivided flats', 'Subdivided flats are left out. Rents are not adjusted for inflation, and recent months are provisional.'],
  ['Two methods joined. The older index', 'Two methods are joined, and the older one moved more smoothly. The index covers existing tenancies as well as new lets, so it lags the market for new lets.'],
  ['Starts April', 'The City of London is not included. Fraud left the count early in the series. Recent counts are revised every month.'],
  ['Reported crime only. Three official files', 'This counts crime reported to the police, from three official files joined together. The rise in recent years is driven by online fraud.'],
  ['The data.gov.hk archive starts', 'Each figure covers twelve months, so the line smooths out quick changes. It is an average across hospital clusters, not one figure for the whole system.'],
  ['Better when higher. Weekday trains only', 'Weekday trains only. A change of schedule can move the measure on its own.'],
  ['A survey estimate with a wide margin of error for one local authority', 'This is a survey estimate with a wide margin of error for one borough. Fewer people have answered the survey in recent years, and the statistics office advises caution with recent figures.'],
  ['Model-based estimate for the five counties', 'This is a model estimate, revised every year, so past months can change. The newest month is preliminary, and one month in the past year is missing.'],
  ['Model-based estimate for the city', 'This is a model estimate, revised every year, so past months can change. The newest month is preliminary.'],
  ['Regional Labour Force Survey estimates are noisy', 'Survey estimates for the region are noisy, and response was poor in recent years. Each figure covers three months, so neighbouring figures share most of their data.'],
  ['Smoothing delays turning points', 'Each figure covers three months, which delays turning points. The newest figure is provisional.'],
  ['Counts crimes reported to and recorded by the police', 'This counts crimes reported to the police, not all crime. A month the police did not report is left out, and recent months can be revised.'],
  ['Survey estimate with a margin of error. There is no', 'This is a survey estimate with a margin of error. The pandemic year has no figure.'],
];

/** The plain note for a source's caveat, where one is written. */
export const plainNote = (caveat: string): string | undefined => plainNotes.find(([p]) => caveat.startsWith(p))?.[1];
