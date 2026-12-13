export function EmptyState({ title, detail }: { title: string; detail?: string }) {
  return (
    <div className="empty-state">
      <p className="empty-title">{title}</p>
      {detail ? <p>{detail}</p> : null}
    </div>
  )
}
