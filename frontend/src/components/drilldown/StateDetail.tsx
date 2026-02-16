import { useEffect, useState } from 'react';
import { drilldownApi, mapApi } from '../../api/client';

interface StateDetailProps {
  state: string;
}

const DOMAINS = [
  'Mammography', 'Colonoscopy', 'CT_MRI', 'PSA', 'Distress_Screening',
  'Tumor_Markers', 'Rehabilitation', 'CCM', 'RPM', 'TCM',
  'Care_Planning', 'Interprof_Consult',
];

export default function StateDetail({ state }: StateDetailProps) {
  const [domainData, setDomainData] = useState<Record<string, any[]>>({});
  const [timeline, setTimeline] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const promises = DOMAINS.map((d) =>
      drilldownApi.stateDomain(state, d).then((data) => [d, data] as const)
    );
    Promise.all([...promises, mapApi.timeline(state)]).then((results) => {
      const tlData = results.pop() as any[];
      setTimeline(tlData);
      const dd: Record<string, any[]> = {};
      for (const [domain, data] of results as unknown as [string, any[]][]) {
        dd[domain] = data;
      }
      setDomainData(dd);
      setLoading(false);
    });
  }, [state]);

  if (loading) return <div className="text-slate-400 text-xs p-4">Loading...</div>;

  return (
    <div className="p-4 space-y-4">
      <h3 className="text-sm font-bold text-white">{state}</h3>

      {/* Timeline sparkline */}
      {timeline.length > 0 && (
        <div>
          <h4 className="text-[10px] text-slate-500 uppercase mb-1">Monthly Spending</h4>
          <div className="flex items-end gap-px h-12">
            {(() => {
              const maxTimeline = Math.max(...timeline.map((d: any) => d.total_paid));
              return timeline.map((t: any, i: number) => (
                <div
                  key={i}
                  className="flex-1 bg-blue-500 rounded-t"
                  style={{ height: `${maxTimeline > 0 ? (t.total_paid / maxTimeline) * 100 : 0}%`, minHeight: 1 }}
                  title={`${t.month}: $${(t.total_paid / 1e6).toFixed(0)}M`}
                />
              ));
            })()}
          </div>
        </div>
      )}

      {/* Domain summary */}
      <div>
        <h4 className="text-[10px] text-slate-500 uppercase mb-1">Survivorship Domains</h4>
        <div className="space-y-1">
          {DOMAINS.map((domain) => {
            const rows = domainData[domain] || [];
            const total = rows.reduce((s: number, r: any) => s + (r.total_paid || 0), 0);
            return (
              <div key={domain} className="flex justify-between text-xs">
                <span className="text-slate-300">{domain.replace(/_/g, ' ')}</span>
                <span className={total > 0 ? 'text-green-400' : 'text-slate-600'}>
                  {total > 0 ? `$${(total / 1e3).toFixed(0)}K` : 'None'}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
