import { number } from "@/lib/format";

/** One measure, one color, every value labelled, so the list is also its own table. */
export function BarList({ rows, unit }: { rows: { name: string; value: number }[]; unit: string }) {
  const top = Math.max(1, ...rows.map((row) => row.value));
  return (
    <ul className="space-y-3">
      {rows.map((row) => (
        <li key={row.name} title={`${row.name}: ${number(row.value)} ${unit}`}>
          <div className="flex justify-between text-sm">
            <span>{row.name}</span>
            <span className="tabular-nums">{number(row.value)}</span>
          </div>
          <div aria-hidden className="mt-1 h-2">
            <div
              className="h-full rounded-r-[4px] bg-series"
              style={{ width: `${(100 * row.value) / top}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}
