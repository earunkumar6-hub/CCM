import type { ReactNode } from "react";

interface Column<T> {
  header: string;
  render: (row: T, index: number) => ReactNode;
}

interface Props<T> {
  columns: Column<T>[];
  rows: T[];
  emptyLabel?: string;
}

export default function DataTable<T>({ columns, rows, emptyLabel }: Props<T>) {
  if (rows.length === 0) {
    return <div className="muted">{emptyLabel ?? "No data"}</div>;
  }
  return (
    <div style={{ overflowX: "auto" }}>
      <table>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.header}>{c.header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => (
            <tr key={idx}>
              {columns.map((c) => (
                <td key={c.header}>{c.render(row, idx)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
