/** A segmented choice between a preference's values. */
export function PreferenceToggle<T extends string>({
  values,
  labels,
  value,
  onChange,
  label,
}: {
  values: readonly T[]
  labels: Record<T, string>
  value: T
  onChange: (value: T) => void
  /** What a screen reader calls the group, where the text beside it is not enough. */
  label?: string
}) {
  return (
    <div className="seg-toggle" role={label ? 'group' : undefined} aria-label={label}>
      {values.map((v) => (
        <button key={v} className={value === v ? 'on' : ''} aria-pressed={value === v} onClick={() => onChange(v)}>
          {labels[v]}
        </button>
      ))}
    </div>
  )
}
