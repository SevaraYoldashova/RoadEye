import type { DamageCategory, ReportSource, VerificationStatus } from './types'

export const CATEGORY_ORDER: DamageCategory[] = [
  'pothole',
  'longitudinal_crack',
  'transverse_crack',
  'alligator_crack',
  'other_damage',
]

export const CATEGORY_LABEL: Record<DamageCategory, string> = {
  pothole: 'Pothole',
  longitudinal_crack: 'Longitudinal Crack',
  transverse_crack: 'Transverse Crack',
  alligator_crack: 'Alligator Crack',
  other_damage: 'Other Road Damage',
}

export const CATEGORY_COLOR: Record<DamageCategory, string> = {
  pothole: '#DC2626',
  longitudinal_crack: '#D97706',
  transverse_crack: '#2563EB',
  alligator_crack: '#7C3AED',
  other_damage: '#475569',
}

/** Light tint of each category colour for chip backgrounds. */
export const CATEGORY_TINT: Record<DamageCategory, string> = {
  pothole: '#FEF0EF',
  longitudinal_crack: '#FEF5E6',
  transverse_crack: '#EAF1FE',
  alligator_crack: '#F2EDFD',
  other_damage: '#EEF1F5',
}

/** Distinct glyph per category so map markers are not colour-only. */
export const CATEGORY_GLYPH: Record<DamageCategory, string> = {
  pothole: '●',
  longitudinal_crack: '│',
  transverse_crack: '─',
  alligator_crack: '▦',
  other_damage: '◆',
}

export function categoryColor(c: string): string {
  return CATEGORY_COLOR[c as DamageCategory] ?? CATEGORY_COLOR.other_damage
}
export function categoryTint(c: string): string {
  return CATEGORY_TINT[c as DamageCategory] ?? CATEGORY_TINT.other_damage
}
export function categoryLabel(c: string): string {
  return CATEGORY_LABEL[c as DamageCategory] ?? c
}

export const STATUS_ORDER: VerificationStatus[] = ['unverified', 'verified', 'rejected']
export const STATUS_LABEL: Record<VerificationStatus, string> = {
  unverified: 'Unverified',
  verified: 'Verified',
  rejected: 'Rejected',
}
export const STATUS_STYLE: Record<VerificationStatus, { fg: string; bg: string; dot: string }> = {
  unverified: { fg: '#92400E', bg: '#FEF3C7', dot: '#D97706' },
  verified: { fg: '#166534', bg: '#DCFCE7', dot: '#16A34A' },
  rejected: { fg: '#991B1B', bg: '#FEE2E2', dot: '#DC2626' },
}
export const STATUS_COLOR: Record<VerificationStatus, string> = {
  unverified: '#D97706',
  verified: '#16A34A',
  rejected: '#94A3B8',
}

export const SOURCE_LABEL: Record<ReportSource, string> = {
  ai_model: 'AI model',
  ai_demo: 'AI demo mode',
  manual: 'Manual entry',
  seed_demo: 'Seeded demonstration',
}
