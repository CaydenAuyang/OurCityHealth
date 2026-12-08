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
  unclear: 'The likely range is too wide to say which way, or how closely, they move.',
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

/** Whether the series was steady enough to read, and whether a gap was looked for. */
export function pairNotes(p: PairVM): Part[][] {
  const notes: Part[][] = [];
  if (p.reliability && p.pairing !== 'news_search') {
    notes.push([`Steadiness of the ${p.pairing === 'news' ? 'news' : 'search'} series: `, { v: p.reliability.v, from: [p.reliability.ptr], derive: 'identity', decimals: 2 }, ` on a scale up to one (${p.reliabilityClass ?? ''}).`]);
  }
  if (p.rank) notes.push(['Place among the cities measured the same way: ', { v: p.rank.position.v, from: [p.rank.position.ptr], derive: 'identity', decimals: 0 }, ' of ', { v: p.rank.of.v, from: [p.rank.of.ptr], derive: 'identity', decimals: 0 }, '.']);
  const g = p.gapTest;
  if (g?.tested && !g.flagged) notes.push(['A stretch in which they parted was looked for. None could be confirmed, which does not mean they agree.']);
  else if (g && !g.tested && g.whyNot) notes.push(['No gap was looked for. ', { text: g.whyNot.text, from: [g.whyNot.ptr] }]);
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
  return ['Across ', { v: c.nPairs.v, from: [c.nPairs.ptr], derive: 'identity', decimals: 0 }, ` issues, ${subject} in ${city.name} ${verb[c.band]}: average correlation `, num(c.r), ', likely between ', num(c.lo), ' and ', num(c.hi), '.'];
}

/** How clear a pair's reading is, for picking a city's lead issue by rule: how far its likely range sits from zero. */
export function clearness(p: PairVM): number {
  if (!p.band || !p.lo || !p.hi) return -1;
  if (p.band === 'high' || p.band === 'middle') return p.lo.v;
  if (p.band === 'opposite') return -p.hi.v;
  return -1;
}
