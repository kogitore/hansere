import type { ReactNode } from 'react'

export function DataTable({ caption, children, dense = false }: { caption: string; children: ReactNode; dense?: boolean }) {
  return (
    <div className="table-wrap">
      <table className={dense ? 'data-table data-table-dense' : 'data-table'}>
        <caption className="sr-only">{caption}</caption>
        {children}
      </table>
    </div>
  )
}
