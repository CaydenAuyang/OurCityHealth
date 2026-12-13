// How closely the voices move together, in words (alignment.json; v3/docs/ALIGNMENT.md). Every
// figure is a stored value from the data file and every sentence is a template chosen by the band,
// which the pipeline reads off the interval and never off the point estimate. A band says what
// moved with what. It never says why.
import type { Band, CityLevelVM, CityVM, IssueVM, PairVM, Pairing } from './data';
import { period, type Part } from './sentence';

/** Bands in the order the site reads them: the clearest first. */
export const BAND_ORDER: Band[] = ['high', 'opposite', 'middle', 'low', 'unclear'];

/** One or two words for a band, for a table cell or a legend. */
export const BAND_NAME: Record<Band, string> = {
  high: 'Closely together',
  middle: 'Together',
  low: 'No strong link',
  opposite: 'Opposite ways',
  unclear: 'Too uncertain',
};

export const BAND_MEANS: Record<Band, string> = {
  high: 'The whole likely range is at or above one half: attention rose and fell closely with the official figure getting worse and better.',
  middle: 'The whole likely range is above zero: attention tended to rise when the official figure got worse.',
  low: 'The likely range includes zero and rules out a strong link either way, and the attention series is steady enough to say so.',
  opposite: 'The whole likely range is below zero: attention tended to fall when the official figure got worse.',
  unclear: 'No reading is given. Each such pair says why, for one of three reasons: the likely range is too wide to say which way they move; the attention series is too noisy to tell a weak link from one hidden by noise; or two forms of the attention measure read differently.',
};

const who = (pairing: Pairing, issue: IssueVM): string =>
  pairing === 'news' ? `News about ${issue.about}` : pairing === 'search' ? `Searches about ${issue.about}` : `News and searches about ${issue.about}`;

export const pairingName = (pairing: Pairing): string =>
  pairing === 'news' ? 'News and the official figure' : pairing === 'search' ? 'Searches and the official figure' : 'News and searches';

/** The voices a pairing compares, for its marks. */
export const pairingVoices = (pairing: Pairing): ('official' | 'news' | 'search')[] =>
  pairing === 'news' ? ['official', 'news'] : pairing === 'search' ? ['official', 'search'] : ['news', 'search'];

/** The sentence a band stands for. */
export function bandSentence(p: PairVM, issue: IssueVM): string {
  const w = who(p.pairing, issue);
  const lower = w.charAt(0).toLowerCase() + w.slice(1);
  if (p.pairing === 'news_search') {
    switch (p.band) {
      case 'high': return `${w} rose and fell closely together.`;
      case 'middle': return `${w} tended to rise and fall together.`;
      case 'low': return `${w} showed no strong link either way.`;
      case 'opposite': return `${w} tended to move in opposite directions.`;
      default: return `It is too uncertain to say whether ${lower} moved together.`;
    }
  }
  switch (p.band) {
    case 'high': return `${w} rose and fell closely with the official figure: up as it got worse, down as it got better.`;
    case 'middle': return `${w} tended to rise when the official figure got worse, and fall when it got better.`;
    case 'low': return `${w} showed no strong link either way with the official figure.`;
    case 'opposite': return `${w} tended to fall when the official figure got worse, and rise when it got better.`;
    default: return `It is too uncertain to say how ${lower} moved with the official figure.`;
  }
}

const unitWords = (p: PairVM): string => (p.frequency === 'A' ? 'years' : p.frequency === 'Q' ? 'quarters' : 'months');

/** "Correlation 0.83, likely between 0.67 and 0.91, over 260 months from January 2005 to September 2026." */
export function pairFigures(p: PairVM): Part[] {
  if (!p.r || !p.lo || !p.hi) return [];
  const num = (f: { v: number; ptr: string }): Part => ({ v: f.v, from: [f.ptr], derive: 'identity', decimals: 2 });
  const out: Part[] = ['Correlation ', num(p.r), ', likely between ', num(p.lo), ' and ', num(p.hi)];
  if (p.n && p.first && p.last) out.push(', over ', { v: p.n.v, from: [p.n.ptr], derive: 'identity', decimals: 0 }, ` ${unitWords(p)} of yearly change from `, period(p.first), ' to ', period(p.last));
  out.push('.');
  return out;
}

/** What a single-form search reading rests on, in words (ALIGNMENT.md: a second form can take a band away and never give one). */
export const SINGLE_FORM =
  'This reading comes from the share of tracked searches alone. A share can move because searches on other issues moved, with no change in these. A second form of the measure, which could take the reading away and never add one, is not yet available here, so it has not had that check, and no stretch in which attention and the official figure parted was looked for.';

/** For a search reading too uncertain to give, which has said why already: why no gap was looked for. */
export const SINGLE_FORM_NO_GAP =
  'No gap was looked for: a gap must show in two forms of the attention measure, and this search series has only the share of tracked searches so far.';

/** Small counts in words, so a sentence counted from the data carries no bare digit. */
const NUM = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen', 'twenty'];
const TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety'];
/** A count in words, so prose never carries an untraced digit (to 999; larger counts stay digits). */
export const inWords = (n: number): string => {
  if (NUM[n] !== undefined) return NUM[n];
  if (!Number.isInteger(n) || n < 0 || n > 999) return String(n);
  if (n < 100) return TENS[Math.floor(n / 10)] + (n % 10 ? `-${NUM[n % 10]}` : '');
  const rest = n % 100;
  return `${NUM[Math.floor(n / 100)]} hundred${rest ? ` and ${inWords(rest)}` : ''}`;
};

/** Why a pair is too uncertain to read, as the data file gives it. */
export const unclearWhy = (p: PairVM): Part[] => (p.band === 'unclear' && p.bandReason ? [' ', { text: p.bandReason.text, from: [p.bandReason.ptr] }] : []);

/** Whether the series was steady enough to read, and whether a gap was looked for. */
export function pairNotes(p: PairVM): Part[][] {
  const notes: Part[][] = [];
  if (p.singleForm && p.pairing === 'search' && p.band !== 'unclear') notes.push([SINGLE_FORM]);
  if (p.reliability && p.pairing !== 'news_search') {
    notes.push([`Steadiness of the ${p.pairing === 'news' ? 'news' : 'search'} series: `, { v: p.reliability.v, from: [p.reliability.ptr], derive: 'identity', decimals: 2 }, ` on a scale up to one (${p.reliabilityClass ?? ''}).`]);
  }
  if (p.rank) notes.push(['Place among the cities measured the same way: ', { v: p.rank.position.v, from: [p.rank.position.ptr], derive: 'identity', decimals: 0 }, ' of ', { v: p.rank.of.v, from: [p.rank.of.ptr], derive: 'identity', decimals: 0 }, '.']);
  const g = p.gapTest;
  if (g?.tested && !g.flagged) notes.push(['A stretch in which they parted was looked for. None could be confirmed, which does not mean they agree.']);
  // A single-form search reading says no gap was looked for in its own note (rescore 5): the data
  // file's reason names the index by its field name, which a reader would not know.
  else if (g && !g.tested && p.singleForm && p.pairing === 'search') {
    if (p.band === 'unclear') notes.push([SINGLE_FORM_NO_GAP]);
  } else if (g && !g.tested && g.whyNot) notes.push(['No gap was looked for. ', { text: g.whyNot.text, from: [g.whyNot.ptr] }]);
  return notes;
}

/** The published pairs of an issue, as the page shows them. */
export const shownPairs = (issue: IssueVM): PairVM[] => issue.pairs.filter((p) => p.published && p.band && p.r);

/** "Across 7 issues, searches here tended to rise when the official figures got worse." */
export function cityLevelParts(c: CityLevelVM, city: CityVM): Part[] {
  const subject = c.voice === 'news' ? 'local news' : 'searches';
  const verb: Record<Band, string> = {
    high: 'rose and fell closely with the official figures',
    middle: 'tended to rise when the official figures got worse',
    low: 'showed no strong link either way with the official figures',
    opposite: 'tended to fall when the official figures got worse',
    unclear: 'moved too uncertainly to say how they follow the official figures',
  };
  const num = (f: { v: number; ptr: string }): Part => ({ v: f.v, from: [f.ptr], derive: 'identity', decimals: 2 });
  // "On average": the figure is the mean of the issues' correlations, and some of them may read the other way.
  const out: Part[] = ['On average across ', { v: c.nPairs.v, from: [c.nPairs.ptr], derive: 'identity', decimals: 0 }, ` issues, ${subject} in ${city.name} ${verb[c.band]}: average correlation `, num(c.r), ', likely between ', num(c.lo), ' and ', num(c.hi), '.'];
  const pairs = city.issues.flatMap(shownPairs).filter((p) => p.pairing === c.voice);
  if (c.voice === 'search' && pairs.length && pairs.every((p) => p.singleForm)) out.push(' Every one of these readings comes from the share of tracked searches alone, with no second form of the measure to check it against yet.');
  return out;
}

/** How clear a pair's reading is, for picking a city's lead issue by rule: how far its likely range sits from zero. */
export function clearness(p: PairVM): number {
  if (!p.band || !p.lo || !p.hi) return -1;
  if (p.band === 'high' || p.band === 'middle') return p.lo.v;
  if (p.band === 'opposite') return -p.hi.v;
  return -1;
}
