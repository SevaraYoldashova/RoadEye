export function LogoMark({ className = 'h-8 w-8' }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <rect width="32" height="32" rx="8" fill="#0F766E" />
      <path d="M4 16c4-6 8-8.5 12-8.5S24 10 28 16c-4 6-8 8.5-12 8.5S8 22 4 16z" fill="none" stroke="#fff" strokeWidth="2" strokeLinejoin="round" />
      <circle cx="16" cy="16" r="3.6" fill="#fff" />
    </svg>
  )
}
export function Logo() {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark />
      <span className="text-[17px] font-semibold tracking-tight text-ink">
        Road<span className="text-brand">Eye</span>
      </span>
    </span>
  )
}
