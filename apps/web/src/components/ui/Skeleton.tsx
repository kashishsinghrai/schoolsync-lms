// Accessible loading skeleton preserving layout dimensions while data fetches.

interface SkeletonProps {
  lines?: number
  label?: string
}

export function Skeleton({ lines = 3, label = 'Loading content' }: SkeletonProps) {
  return (
    <div className="vs-skeleton" aria-busy="true" aria-label={label} role="status">
      <span className="vs-sr-only">{label}</span>
      {Array.from({ length: lines }).map((_, idx) => (
        <div
          key={idx}
          className={`vs-skeleton__bar${idx === 0 ? ' vs-skeleton__bar--wide' : ''}`}
        />
      ))}
    </div>
  )
}
