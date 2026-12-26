// Responsive horizontally-scrollable data table wrapper with scoped headers.

import type { ReactNode } from 'react'

export interface TableColumn<T> {
  key: string
  header: string
  render: (row: T) => ReactNode
  numeric?: boolean
  noWrap?: boolean
}

interface TableProps<T> {
  caption: string
  columns: readonly TableColumn<T>[]
  rows: readonly T[]
  getRowKey: (row: T) => string
}

export function Table<T>({ caption, columns, rows, getRowKey }: TableProps<T>) {
  return (
    <div className="vs-table-wrap">
      <div className="vs-table-scroll">
        <table className="vs-table">
          <caption className="vs-sr-only">{caption}</caption>
          <thead>
            <tr>
              {columns.map((col) => (
                <th
                  key={col.key}
                  scope="col"
                  className={[
                    col.numeric ? 'vs-table__num' : '',
                    col.noWrap ? 'vs-nowrap' : '',
                  ]
                    .filter(Boolean)
                    .join(' ') || undefined}
                >
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={getRowKey(row)}>
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={[
                      col.numeric ? 'vs-table__num tabular-nums' : '',
                      col.noWrap ? 'vs-nowrap' : '',
                    ]
                      .filter(Boolean)
                      .join(' ') || undefined}
                  >
                    {col.render(row)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
