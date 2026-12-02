import type { MetaResponse } from '../api/types'
import { formatUkDateTime } from '../lib/format'

export function FooterNote({ meta }: { meta: MetaResponse }) {
  const sources = Object.entries(meta.data.source_urls)
  return (
    <footer className="space-y-2 text-sm text-slate-700">
      <p>
        Data fetched {formatUkDateTime(meta.data.fetched_at)}. {meta.data.actual_rows.toLocaleString('en-GB')}{' '}
        actual rows, {meta.data.forecast_rows.toLocaleString('en-GB')} forecast rows.{' '}
        {sources.map(([name, url], index) => (
          <span key={name}>
            {index > 0 ? ' · ' : ''}
            <a className="text-blue-800 underline" href={url} target="_blank" rel="noreferrer">
              {name}
            </a>
          </span>
        ))}
      </p>
      <p>Error = forecast − actual. Positive means wind was over-forecast.</p>
    </footer>
  )
}
