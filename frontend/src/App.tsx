import { useEffect, useState } from 'react'

interface Device {
  device_id: string
  name: string
  device_type: 'router' | 'switch' | 'server'
  ip_address: string
  status: 'online' | 'offline'
}

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const loadDevices = async () => {
      try {
        const response = await fetch('/api/devices')
        if (!response.ok) {
          throw new Error(`Device API returned ${response.status}`)
        }
        setDevices(await response.json())
      } catch (requestError) {
        setError(requestError instanceof Error ? requestError.message : 'Unable to load devices')
      } finally {
        setLoading(false)
      }
    }

    void loadDevices()
  }, [])

  const onlineCount = devices.filter((device) => device.status === 'online').length
  const offlineCount = devices.filter((device) => device.status === 'offline').length

  return (
    <main className="dashboard">
      <header className="header">
        <div>
          <p className="eyebrow">Network operations</p>
          <h1>NetPulse</h1>
        </div>
        <span className="sync-state" aria-label="API status">Live inventory</span>
      </header>

      {loading && <p className="state-message" role="status">Loading devices...</p>}
      {error && <p className="state-message error" role="alert">{error}</p>}

      {!loading && !error && (
        <>
          <section className="summary" aria-label="Device summary">
            <article className="summary-card"><span>Total Devices</span><strong>{devices.length}</strong></article>
            <article className="summary-card online"><span>Online Devices</span><strong>{onlineCount}</strong></article>
            <article className="summary-card offline"><span>Offline Devices</span><strong>{offlineCount}</strong></article>
          </section>

          {devices.length === 0 ? (
            <p className="state-message">No devices are registered.</p>
          ) : (
            <section className="inventory" aria-labelledby="inventory-heading">
              <h2 id="inventory-heading">Device inventory</h2>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>ID</th><th>Name</th><th>Type</th><th>IP address</th><th>Status</th></tr>
                  </thead>
                  <tbody>
                    {devices.map((device) => (
                      <tr key={device.device_id}>
                        <td className="device-id">{device.device_id}</td>
                        <td>{device.name}</td>
                        <td>{device.device_type}</td>
                        <td>{device.ip_address}</td>
                        <td><span className={`status ${device.status}`}>{device.status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}
    </main>
  )
}

export default App
