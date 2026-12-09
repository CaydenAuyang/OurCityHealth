// What each voice can and can't tell you, and the stretches where the drawn lines parted, as
// sentences (Cayden, 2026-12-09: the site informs and educates; it makes no claim).
// The words are written by hand in config/voice-notes.ts; every number and period here comes
// from a data file and keeps its pointer (BRIEF.md rule 1).
import { newsNotes, officialNotes, officialNotesById, searchNotes, type OfficialNote } from '../config/voice-notes';
import type { AttentionVM, IssueVM, ObservationVM, OfficialVM } from './data';
import { lowerFirst, periodLabel } from './format';
import { roundHalfAway } from './series';
import { period, type Part } from './sentence';

export interface VoiceNote {
  voice: 'official' | 'news' | 'search';
  can: Part[];
  cant: Part[];
}

const PERIOD_WORD: Record<string, string> = { M: 'month', Q: 'quarter', A: 'year' };

/** What one figure covers, said against the city: a city-wide figure hides its neighbourhoods. */
function scopeWords(o: OfficialVM): Part[] {
  const area = { text: o.areaT.text, from: [o.areaT.ptr] };
  switch (o.scope) {
    case 'metro':
      return ['It covers ', area, ', so it mixes the city with its suburbs and cannot show differences inside it.'];
    case 'wider':
      return ['It covers ', area, ', an area wider than the city, so it cannot show the city on its own, let alone its neighbourhoods.'];
    case 'narrower':
      return ['It is measured in only part of the city (', area, '), which may not match the city as a whole.'];
    default:
      return ['It is one figure for the whole city, so it cannot show which neighbourhoods are doing better or worse.'];
  }
}

/** How late the figure comes out, from the data file's release lag. */
function lagWords(o: OfficialVM): Part[] {
  if (!o.lag || o.lag.v < 1) return [];
  const per = PERIOD_WORD[o.frequency] ?? 'period';
  if (roundHalfAway(o.lag.v, 0) === 1) return [` Each figure comes out about a month after the ${per} it covers.`];
  // A long lag is worth its consequence in words: the line stops well short of today.
  const far = o.lag.v >= 6 ? ', so the line stops well short of today' : '';
  return [' Each figure comes out about ', { v: o.lag.v, from: [o.lag.ptr], derive: 'identity', decimals: 0 }, ` months after the ${per} it covers${far}.`];
}

/** The hand-written note for a measure: by indicator id where one short title names different
 * measures in different places, otherwise by short title. */
function noteFor(o: OfficialVM): OfficialNote | undefined {
  return officialNotesById[o.indicatorId] ?? officialNotes[o.title];
}

export function officialNote(o: OfficialVM): VoiceNote {
  const n = noteFor(o);
  return {
    voice: 'official',
    can: n ? [n.can] : ['How ', { text: lowerFirst(o.titleT.text), from: [o.titleT.ptr] }, ' moved, as the publisher counts it.'],
    cant: [...(n ? [n.cant, ' '] : []), ...scopeWords(o), ...lagWords(o)],
  };
}

export function newsNote(a: AttentionVM, issueId: string): VoiceNote {
  const n = newsNotes[issueId];
  const out = a.outlets;
  // Local newsrooms are shrinking. The panel's own count says how many still publish.
  const press: Part[] = [' Local newsrooms have been shrinking, so fewer stories get written at all, and a beat that loses its reporter can fall quiet with nothing changing in the city.'];
  if (out && out.latest.v < out.first.v)
    press.push(' Of this city’s outlets, ', { v: out.latest.v, from: [out.latest.ptr], derive: 'identity', decimals: 0 }, ' published in ', period(out.latest.month), ', against ', { v: out.first.v, from: [out.first.ptr], derive: 'identity', decimals: 0 }, ' in ', period(out.first.month), '.');
  return { voice: 'news', can: [n?.can ?? 'How much of the local news was about this issue.'], cant: [...(n ? [n.cant] : []), ...press] };
}

export function searchNote(issueId: string): VoiceNote {
  const n = searchNotes[issueId];
  return {
    voice: 'search',
    can: [n?.can ?? 'How often people searched for the terms listed below.'],
    cant: [
      ...(n ? [n.cant, ' '] : []),
      'It counts only these terms, in the language they are written in, so people who use other words or another language are missed, and it leans to people who search online at all.',
    ],
  };
}

/** The notes for every voice drawn on an issue page, in the order the page shows the voices. */
export function voiceNotes(issue: IssueVM): VoiceNote[] {
  const out: VoiceNote[] = [];
  if (issue.official) out.push(officialNote(issue.official));
  if (issue.news?.drawn) out.push(newsNote(issue.news, issue.id));
  if (issue.search?.drawn) out.push(searchNote(issue.id));
  return out;
}

// ------------------------------------------------------------------ where the lines parted

/**
 * Where the official line stood against a year earlier, in its own words: "the unemployment rate
 * ran lower", "price rises ran faster". "Ran" needs no agreement, so one verb fits "the shelter
 * count" and "felony complaints" alike.
 */
function officialMoved(o: OfficialVM, dir: ObservationVM['officialDirection']): Part[] {
  const worse = dir === 'worsening';
  const cmp = o.worseWhen === 'faster' ? (worse ? 'faster' : 'slower') : o.worseWhen === 'lower' ? (worse ? 'lower' : 'higher') : worse ? 'higher' : 'lower';
  // Where lower is the bad direction, "higher" alone would read like agreement with attention
  // that also ran higher, so the words say which way is better.
  const plain = o.worseWhen === 'lower' ? `${cmp}, which is ${worse ? 'worse' : 'better'}` : cmp;
  const phrase = noteFor(o)?.phrase;
  return phrase ? [`${phrase} ran ${plain}`] : ['the official figure (', { text: o.titleT.text, from: [o.titleT.ptr] }, `) ran ${plain}`];
}

/** When: "In 2023" for a calendar year, otherwise "From August 2022 to May 2024". */
function when(x: ObservationVM): Part[] {
  const [sy, sm] = x.startText.text.split('-');
  const [ey, em] = x.endText.text.split('-');
  if (sy === ey && sm === '01' && em === '12') return ['In ', { text: sy, from: [x.startText.ptr] }];
  // Within one year the year is said once: "From April to November 2023".
  if (sy === ey) return ['From ', { text: periodLabel(x.startText.text).split(' ')[0], from: [x.startText.ptr] }, ' to ', period(x.endText)];
  return ['From ', period(x.startText), ' to ', period(x.endText)];
}

/**
 * One stretch in plain words, with its dates. It says what the lines did and never why, and never
 * that one voice was right: "From April to November 2023, news coverage of the economy ran higher
 * than a year earlier, while the unemployment rate ran lower."
 *
 * The comparison is with a year earlier because that is what the data holds: in every month of a
 * stretch, each drawn 12-month average stood above or below its own value twelve months before.
 * "Rose" or "fell" would read as movement within those months, which a line need not show: New
 * York's economy news line fell from April to November 2023 while it still stood above a year
 * earlier (pre-merge review, 2026-12-09).
 */
export function observationSentence(x: ObservationVM, issue: IssueVM): Part[] {
  const who = x.voice === 'news' ? `news coverage of ${issue.about}` : `searches about ${issue.about}`;
  const att = x.attentionDirection === 'rising' ? 'higher' : 'lower';
  return [...when(x), `, ${who} ran ${att} than a year earlier, while `, ...officialMoved(issue.official!, x.officialDirection), '.'];
}

/**
 * The note that always goes with these sentences. A split this long happens by chance between
 * unrelated series, and only the formal test can call one confirmed.
 */
export function chanceNote(xs: ObservationVM[]): string {
  const one = xs.length === 1;
  const confirmed = xs.filter((x) => x.confirmed).length;
  const split = one ? 'a split like this' : 'splits like these';
  const test =
    confirmed === 0
      ? one
        ? ' Only the formal gap test can confirm one, and it has not confirmed this one.'
        : ' Only the formal gap test can confirm one, and it has not confirmed any of these.'
      : confirmed === xs.length
        ? ' The formal gap test confirmed ' + (one ? 'this one.' : 'each of these.')
        : ' Only the formal gap test can confirm one. It confirmed the ones marked confirmed, and no others.';
  return `Over this much history, ${split} can happen by chance, so ${one ? 'it does' : 'they do'} not show that either voice got it wrong.${test}`;
}
