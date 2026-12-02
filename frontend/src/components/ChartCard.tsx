import type { ReactNode } from 'react'

export function ChartCard({
  title,
  subtitle,
  children,
  caption,
}: {
  title: string
  subtitle?: string
  children: ReactNode
  caption?: string
}) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
      {subtitle ? <p className="mt-1 text-sm text-slate-600">{subtitle}</p> : null}
      <div className="mt-3">{children}</div>
      {caption ? <p className="mt-3 text-sm text-slate-700">{caption}</p> : null}
    </section>
  )
}

export function ChartMessage({ title, message }: { title: string; message: string }) {
  return (
    <ChartCard title={title}>
      <p className="py-10 text-center text-sm text-slate-700">{message}</p>
    </ChartCard>
  )
}
