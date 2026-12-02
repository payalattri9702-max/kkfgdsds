import { useEffect, useState } from 'react'

function App() {
  const [status, setStatus] = useState<string>('loading')

  useEffect(() => {
    let cancelled = false

    fetch('/api/health')
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`)
        }
        return (await response.json()) as { status: string }
      })
      .then((body) => {
        if (!cancelled) {
          setStatus(body.status)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setStatus('unavailable')
        }
      })

    return () => {
      cancelled = true
    }
  }, [])

  return (
    <main className="mx-auto max-w-3xl p-8">
      <h1 className="text-3xl font-semibold">UK Wind Forecast Monitor</h1>
      <p className="mt-4">API status: {status}</p>
    </main>
  )
}

export default App
