import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '../api/rest'
import { ErrorNote, Panel } from '../components/ui'

export function Experiments() {
  const { data, error } = useQuery({ queryKey: ['experiments'], queryFn: api.experiments, refetchInterval: 3000 })
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Experiments</h1>
      <ErrorNote error={error} />
      <Panel>
        {data?.length === 0 ? (
          <p className="text-muted">
            Nothing here yet. <Link className="text-accent" to="/">Create an experiment.</Link>
          </p>
        ) : (
          <table className="w-full">
            <thead>
              <tr>
                <th>Name</th>
                <th>Created</th>
                <th>Runs</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data?.map((e) => (
                <tr key={e.id}>
                  <td>
                    <Link className="text-accent" to={`/experiments/${e.id}`}>{e.name}</Link>
                  </td>
                  <td className="text-muted">{new Date(e.created_at).toLocaleString()}</td>
                  <td>
                    {Object.entries(e.run_counts).map(([status, n]) => `${n} ${status}`).join(', ') || 'not launched'}
                  </td>
                  <td className="text-right">
                    <Link className="text-accent" to={`/experiments/${e.id}/report`}>Report</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </div>
  )
}
