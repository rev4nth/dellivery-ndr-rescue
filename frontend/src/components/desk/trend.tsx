"use client";

import { useState } from "react";

import { number } from "@/lib/format";
import type { Metrics, TrendPoint } from "@/types/desk";

const SERIES = [
  ["contacted", "First messages"],
  ["rescued", "Rescued"],
  ["escalated", "Sent to the desk"],
] as const satisfies readonly (readonly [keyof TrendPoint, string])[];

const TZ = "Asia/Kolkata";
const moment = (at: string, unit: string) =>
  new Date(at).toLocaleString("en-IN", {
    timeZone: TZ,
    day: "numeric",
    month: "short",
    ...(unit === "hour" ? { hour: "numeric" } : {}),
  });

/**
 * One small chart per measure. They differ by a factor of hundreds, so a shared scale would hide
 * the small ones; each chart states its own peak instead.
 */
export function Trend({ trend }: { trend: Metrics["trend"] }) {
  const [active, setActive] = useState<number | null>(null);
  const { points, unit } = trend;
  if (!points.length)
    return (
      <p className="py-6 text-sm text-muted-foreground">
        The trend starts when the first message is sent.
      </p>
    );
  const shown = active === null ? null : points[active];
  return (
    <div onMouseLeave={() => setActive(null)}>
      <div className="grid gap-x-8 gap-y-5 sm:grid-cols-3">
        {SERIES.map(([key, name]) => {
          const values = points.map((point) => point[key]);
          const top = Math.max(1, ...values);
          const total = values.reduce((sum, value) => sum + value, 0);
          return (
            <figure key={key}>
              <figcaption className="flex items-baseline justify-between text-sm">
                <span>{name}</span>
                <span className="figures font-medium">
                  {number(shown ? Number(shown[key]) : total)}
                </span>
              </figcaption>
              <div aria-hidden className="mt-2 flex h-24 items-end gap-[2px] border-b border-input">
                {values.map((value, index) => (
                  <div
                    key={points[index].at}
                    onMouseEnter={() => setActive(index)}
                    className="flex h-full max-w-10 flex-1 items-end"
                  >
                    <div
                      className={`w-full rounded-t-[3px] ${active === null || active === index ? "bg-series" : "bg-series/35"}`}
                      style={{ height: value ? `max(3px, ${(100 * value) / top}%)` : 0 }}
                    />
                  </div>
                ))}
              </div>
              <p className="figures mt-1.5 text-sm text-muted-foreground">
                {total ? `Peak ${number(top)} in one ${unit}` : "None yet"}
              </p>
            </figure>
          );
        })}
      </div>
      <p className="mt-3 text-sm text-muted-foreground">
        {shown
          ? moment(shown.at, unit)
          : points.length > 1
            ? `${moment(points[0].at, unit)} to ${moment(points[points.length - 1].at, unit)}, per ${unit}`
            : `${moment(points[0].at, unit)}, per ${unit}`}
      </p>
      {/* The wrapper is hidden, not the table: a hidden table can still widen the page. */}
      <div className="sr-only">
        <table>
          <caption>Activity per {unit}</caption>
          <thead>
            <tr>
              <th scope="col">Time</th>
              {SERIES.map(([key, name]) => (
                <th key={key} scope="col">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {points.map((point) => (
              <tr key={point.at}>
                <th scope="row">{moment(point.at, unit)}</th>
                {SERIES.map(([key]) => (
                  <td key={key}>{point[key]}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
