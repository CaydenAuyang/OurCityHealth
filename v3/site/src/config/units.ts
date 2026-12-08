// Units that are counts of events or people. A count is not ranked (it grows with a place's size),
// and a change in one is judged against chance (lib/compare.ts).
export const COUNT_UNIT = /^number\b|reported to the police|^offences per month$|^crimes$|^accidents$|^deaths$|^complaints$|^people$|^casualties\b/;
