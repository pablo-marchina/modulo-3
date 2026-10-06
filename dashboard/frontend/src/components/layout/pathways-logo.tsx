import { COLORS } from "@/lib/colors";

/** The Pathways mark: three connected points, drawn from the group's logo. */
export function PathwaysMark({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 84 86" aria-hidden="true" focusable="false" className={className}>
      <line x1="12" y1="43" x2="72" y2="12" stroke={COLORS.brandBlue} strokeWidth="7" strokeLinecap="round" />
      <line x1="12" y1="43" x2="72" y2="73" stroke={COLORS.brandGreen} strokeWidth="7" strokeLinecap="round" />
      <circle cx="72" cy="12" r="9" fill={COLORS.brandBlue} />
      <circle cx="72" cy="73" r="9" fill={COLORS.brandGreen} />
      <circle cx="12" cy="43" r="9" fill={COLORS.navy} />
    </svg>
  );
}

/** The Pathways logo: the mark followed by the name, "Path" in blue and "ways" in green. */
export function PathwaysLogo({ className = "" }: { className?: string }) {
  return (
    <span role="img" aria-label="Pathways" className={`inline-flex items-center gap-2 ${className}`}>
      <PathwaysMark className="h-7 w-7 shrink-0" />
      <span aria-hidden="true" className="text-2xl font-bold leading-none tracking-tight">
        <span className="text-brand-700">Path</span>
        <span className="text-accent-700">ways</span>
      </span>
    </span>
  );
}
