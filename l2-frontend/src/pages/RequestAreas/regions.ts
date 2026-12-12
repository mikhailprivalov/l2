export const OTHER = 'Без группы';

export type Entry = {
  area: string;
  localization: string;
  method: string;
  title: string;
  short_title: string;
};
export type Directory = Record<number, Entry | null>;

export function normalize(value: unknown): string {
  return String(value || '').toLowerCase().replace(/а(?=0[0-9][.])/g, 'a').replace(/ё/g, 'е')
    .replace(/[^a-zа-я0-9]+/g, ' ')
    .trim();
}

export function sortedAreas(values: string[]): string[] {
  return [...new Set(values)].sort((a, b) => {
    if (a === OTHER) return 1;
    if (b === OTHER) return -1;
    return a.localeCompare(b, 'ru');
  });
}

export function areasOf(row: { areas?: string[] }): string[] {
  return row.areas?.length ? row.areas.map(area => area || OTHER) : [OTHER];
}

// The picker supplies the complete set of selectable IDs, titles and codes.
// Directory entries can only add grouping and search terms to those rows.
export function describe(row, directory: Directory) {
  const entry = directory[row.pk];
  const zone = entry?.area || OTHER;
  const group = entry?.localization || zone;
  const title = String(row.hospitalTitle || '').trim() || row.full_title || row.title || row.short_title || 'Без названия';
  const code = String(row.internal_code || '').trim() || (`ID ${row.pk}`);
  const terms = normalize([
    row.full_title, row.hospitalTitle, row.title, row.short_title, code, row.code, row.pk,
    entry?.title, entry?.short_title, entry?.method, zone, group,
  ].join(' '));
  return {
    pk: row.pk, title, code, zone, group, terms,
  };
}
