// Small counts written as words, worked out from the data and never typed by hand.
const WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];
export const countWord = (n: number): string => WORDS[n] ?? String(n);
export const capital = (s: string): string => s.charAt(0).toUpperCase() + s.slice(1);
/** "a, b and c", or with another joining word: "a or b". */
export const listOf = (items: string[], join = 'and'): string => (items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} ${join} ${items[items.length - 1]}`);
