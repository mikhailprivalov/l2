type FinSourceRow = { pk: number; title: string; order_weight?: number | null };
type BaseRow = { pk: number; fin_sources?: FinSourceRow[] };

export default function finSourceOptionsForBase(bases: BaseRow[] | undefined, basePk?: number | null) {
  const found = (bases || []).find((row) => row.pk === basePk);
  return (found?.fin_sources || [])
    .map((row) => ({
      id: row.pk,
      label: row.title,
      orderWeight: Number(row.order_weight) || 0,
    }))
    .sort((a, b) => {
      if (b.orderWeight !== a.orderWeight) {
        return b.orderWeight - a.orderWeight;
      }
      return String(a.label || '').localeCompare(String(b.label || ''), 'ru');
    });
}
