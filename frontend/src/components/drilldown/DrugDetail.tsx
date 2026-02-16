import { useEffect, useState } from 'react';
import { drilldownApi } from '../../api/client';

interface DrugDetailProps {
  code: string;
}

export default function DrugDetail({ code }: DrugDetailProps) {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    drilldownApi.hcpcs(code).then((d) => {
      setData(d);
      setLoading(false);
    });
  }, [code]);

  if (loading) return <div className="text-slate-400 text-xs p-4">Loading...</div>;

  const totalSpending = data.reduce((s, r) => s + (r.total_paid || 0), 0);
  const totalProviders = data.reduce((s, r) => s + (r.provider_count || 0), 0);

  // Group by state
  const byState: Record<string, number> = {};
  for (const row of data) {
    byState[row.state] = (byState[row.state] || 0) + row.total_paid;
  }
  const topStates = Object.entries(byState)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 15);

  return (
    <div className="p-4 space-y-4">
      <div>
        <h3 className="text-sm font-bold text-white">{code}</h3>
        <div className="text-sm text-green-400">
          ${totalSpending >= 1e9 ? `${(totalSpending / 1e9).toFixed(2)}B` : `${(totalSpending / 1e6).toFixed(2)}M`}
        </div>
      </div>

      <div>
        <h4 className="text-[10px] text-slate-500 uppercase mb-1">Top States</h4>
        <div className="space-y-1">
          {topStates.map(([state, spending]) => (
            <div key={state} className="flex justify-between text-xs">
              <span className="text-slate-300">{state}</span>
              <span className="text-green-400">${(spending / 1e6).toFixed(1)}M</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
