const mwFormat = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 0 })
const ukDateTime = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/London',
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})
const ukDate = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/London',
  day: 'numeric',
  month: 'short',
})
const ukTime = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/London',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

export function formatMw(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return `${mwFormat.format(value)} MW`
}

export const GATE_TIME = /^([01]\d|2[0-3]):[0-5]\d$/

export function formatGw(valueMw: number): string {
  return (valueMw / 1000).toFixed(1)
}

export function formatGwTick(valueMw: number): string {
  return `${formatGw(valueMw)} GW`
}

export function formatPercent(ratio: number | null | undefined): string {
  if (ratio === null || ratio === undefined || Number.isNaN(ratio)) return '—'
  return `${(ratio * 100).toFixed(1)}%`
}

export function formatSignedMw(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const sign = value > 0 ? '+' : ''
  return `${sign}${mwFormat.format(value)} MW`
}

export function formatUkDateTime(iso: string): string {
  return ukDateTime.format(new Date(iso))
}

export function formatUkDate(iso: string): string {
  return ukDate.format(new Date(iso))
}

export function formatUkTime(iso: string): string {
  return ukTime.format(new Date(iso))
}

export function formatHours(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(1)
}

export function addDays(isoDate: string, days: number): string {
  const [year, month, day] = isoDate.split('-').map(Number)
  const date = new Date(Date.UTC(year, month - 1, day))
  date.setUTCDate(date.getUTCDate() + days)
  return date.toISOString().slice(0, 10)
}
