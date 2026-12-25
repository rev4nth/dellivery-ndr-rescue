import { number } from "@/lib/format";

/** One measure in one colour, every value labelled, so the chart is also its own table. */
export function BarList({
  rows,
  unit,
  total,
}: {
  rows: { name: string; value: number }[];
  unit: string;
  /** Show each value as a share of this number as well. */
  total?: number;
}) {
  const top = Math.max(1, ...rows.map((row) => row.value));
  return (
    <ul className="space-y-3.5">
      {rows.map((row) => (
        <li key={row.name}>
          <div className="figures flex justify-between gap-3 text-sm">
            <span>{row.name}</span>
            <span>
              <span className="font-medium">{number(row.value)}</span>
              {total ? (
                <span className="ml-2 inline-block w-10 text-right text-muted-foreground">
                  {Math.round((100 * row.value) / total)}%
                </span>
              ) : (
                <span className="sr-only"> {unit}</span>
              )}
            </span>
          </div>
          <div aria-hidden className="mt-1.5 h-1.5 rounded-full bg-track">
            <div
              className="h-full rounded-full bg-series"
              style={{ width: `${(100 * row.value) / top}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}
