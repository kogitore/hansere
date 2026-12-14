import './thinking.css'

function shownText(text: string, done: boolean): string {
  if (!done) return text
  const stripped = text.replace(/(?:\u2026|\.{3})+$/, '')
  if (stripped === text) return text
  return stripped.replace(/\s+$/, '')
}

export function ThinkingSteps({ steps }: { steps: readonly { id: string; text: string; done: boolean }[] }) {
  const settled = steps.length > 0 && steps.every((step) => step.done)
  return (
    <ol className={settled ? 'thinking-steps sr-only' : 'thinking-steps'} aria-live="polite">
      {steps.map((step) => (
        <li key={step.id} className={step.done ? 'is-checked' : undefined} data-done={step.done ? 'true' : undefined}>
          {step.done ? <span aria-hidden="true">✓</span> : null}
          <span>{shownText(step.text, step.done)}</span>
        </li>
      ))}
    </ol>
  )
}
