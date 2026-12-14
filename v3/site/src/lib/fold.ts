// A name as a visitor's search compares it: no accents, lower case, one space between words.
// NFD takes the accent off most letters (é, ü, ș). A few Latin letters have no accent to take off
// and are written here as the plain letters people type for them: Łódź is found as "lodz",
// Diyarbakır as "diyarbakir". Used on both sides of a match, so a name and what is typed agree.
const PLAIN: Record<string, string> = { ł: 'l', ı: 'i', ø: 'o', đ: 'd', ð: 'd', ß: 'ss', æ: 'ae', œ: 'oe', þ: 'th' };

export const fold = (s: string): string =>
  s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[łıøđðßæœþ]/g, (ch) => PLAIN[ch] ?? ch)
    .replace(/\s+/g, ' ')
    .trim();
