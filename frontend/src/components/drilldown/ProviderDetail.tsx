import { useEffect, useState } from 'react';
import { drilldownApi } from '../../api/client';
import { useDrilldownStore } from '../../stores/drilldownStore';

interface ProviderDetailProps {
  npi: string;
}

export default function ProviderDetail({ npi }: ProviderDetailProps) {
  const [data, setData] = useState<any[]>([]);
  const [timeline, setTimeline] = useState<any[]>([]);
  const [flows, setFlows] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [flowDir, setFlowDir] = useState<'outgoing' | 'incoming'>('outgoing');
  const openProvider = useDrilldownStore((s) => s.openProvider);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      drilldownApi.provider(npi),
      drilldownApi.providerTimeline(npi),
      drilldownApi.billingFlows(npi, 'outgoing'),
    ]).then(([detail, tl, fl]) => {
      setData(detail);
      setTimeline(tl);
      setFlows(fl);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, [npi]);

  // Reload flows when direction changes
  useEffect(() => {
    drilldownApi.billingFlows(npi, flowDir).then(setFlows).catch(() => {});
  }, [npi, flowDir]);

  if (loading) return <div className="text-slate-400 text-xs p-4">Loading...</div>;

  const info = data[0];
  if (!info) return <div className="text-slate-500 text-xs p-4">No data found</div>;

  const totalSpending = data.reduce((sum, r) => sum + (r.total_paid || 0), 0);

  return (
    <div className="p-4 space-y-4">
      <div>
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-bold text-white">{info.provider_name}</h3>
          {info.entity_class && (
            <span className={`text-[9px] px-1.5 py-0.5 rounded font-medium ${
              info.entity_class === 'Organization'
                ? 'bg-amber-600/20 text-amber-400 border border-amber-600/30'
                : 'bg-sky-600/20 text-sky-400 border border-sky-600/30'
            }`}>
              {info.entity_class === 'Organization' ? 'Organization' : 'Individual'}
            </span>
          )}
        </div>
        <div className="text-xs text-slate-400">
          NPI: {info.npi} | {info.city}, {info.state} | {info.provider_type}
        </div>
        <div className="text-sm text-green-400 mt-1">
          ${(totalSpending / 1e6).toFixed(2)}M total
        </div>
      </div>

      {/* Top codes */}
      <div>
        <h4 className="text-[10px] text-slate-500 uppercase mb-1">Top HCPCS Codes</h4>
        <div className="space-y-1">
          {data.slice(0, 15).map((row, i) => (
            <div key={i} className="flex justify-between text-xs">
              <span className="text-slate-300">{row.hcpcs_code}</span>
              <span className="text-green-400">${(row.total_paid / 1e3).toFixed(1)}K</span>
            </div>
          ))}
        </div>
      </div>

      {/* Timeline sparkline */}
      {timeline.length > 0 && (
        <div>
          <h4 className="text-[10px] text-slate-500 uppercase mb-1">Monthly Spending</h4>
          <div className="flex items-end gap-px h-12">
            {(() => {
              const maxTimeline = Math.max(...timeline.map((d) => d.total_paid));
              return timeline.map((t, i) => (
                <div
                  key={i}
                  className="flex-1 bg-blue-500 rounded-t"
                  style={{ height: `${maxTimeline > 0 ? (t.total_paid / maxTimeline) * 100 : 0}%`, minHeight: 1 }}
                  title={`${t.month}: $${(t.total_paid / 1e3).toFixed(0)}K`}
                />
              ));
            })()}
          </div>
        </div>
      )}

      {/* Billing Flows */}
      {flows.length > 0 && (
        <div>
          <div className="flex items-center justify-between mb-1">
            <h4 className="text-[10px] text-slate-500 uppercase">Billing Network</h4>
            <div className="flex bg-slate-800 rounded p-0.5">
              {(['outgoing', 'incoming'] as const).map((dir) => (
                <button
                  key={dir}
                  onClick={() => setFlowDir(dir)}
                  className={`px-2 py-0.5 text-[9px] rounded ${
                    flowDir === dir ? 'bg-cyan-600 text-white' : 'text-slate-500'
                  }`}
                >
                  {dir === 'outgoing' ? 'Bills For' : 'Billed By'}
                </button>
              ))}
            </div>
          </div>
          <div className="space-y-1 max-h-36 overflow-y-auto">
            {flows.slice(0, 20).map((f: any, i: number) => (
              <button
                key={i}
                onClick={() => openProvider(f.other_npi, f.other_name)}
                className="w-full text-left flex justify-between text-xs py-0.5 hover:bg-slate-800 rounded px-1"
              >
                <span className="text-slate-300 truncate flex-1 mr-2">
                  {f.other_name || f.other_npi}
                  {f.other_state && <span className="text-slate-500 ml-1">({f.other_state})</span>}
                </span>
                <span className="text-cyan-400 shrink-0">
                  ${(f.total_paid / 1e3).toFixed(0)}K
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
