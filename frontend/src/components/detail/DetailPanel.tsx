import { useDrilldownStore } from '../../stores/drilldownStore';
import ProviderDetail from '../drilldown/ProviderDetail';
import StateDetail from '../drilldown/StateDetail';
import DrugDetail from '../drilldown/DrugDetail';
import QueryResults from '../agent/QueryResults';

export default function DetailPanel() {
  const { type, id, label, queryResult, close } = useDrilldownStore();

  if (!type) return null;

  return (
    <div className="w-80 bg-slate-900 border-l border-slate-700 flex flex-col overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-slate-700 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <TypeBadge type={type} />
          <h3 className="text-xs font-bold text-white truncate">{label}</h3>
        </div>
        <button
          onClick={close}
          className="text-slate-500 hover:text-white text-lg ml-2 shrink-0"
        >
          &times;
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto">
        {type === 'provider' && id && <ProviderDetail npi={id} />}
        {type === 'state' && id && <StateDetail state={id} />}
        {type === 'hcpcs' && id && <DrugDetail code={id} />}
        {type === 'query' && queryResult && (
          <div className="p-3">
            <div className="text-[10px] text-slate-500 uppercase mb-2">
              {queryResult.row_count} results
              {queryResult.truncated && ' (truncated)'}
            </div>
            <QueryResults result={queryResult} />
            {queryResult.sql && (
              <details className="mt-3">
                <summary className="text-[9px] text-slate-500 cursor-pointer hover:text-slate-300">
                  View SQL
                </summary>
                <pre className="text-[9px] text-cyan-400/70 bg-slate-950 p-2 rounded mt-1 overflow-x-auto whitespace-pre-wrap">
                  {queryResult.sql}
                </pre>
              </details>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function TypeBadge({ type }: { type: string }) {
  const colors: Record<string, string> = {
    provider: 'bg-red-900/50 text-red-400 border-red-700',
    state: 'bg-green-900/50 text-green-400 border-green-700',
    hcpcs: 'bg-orange-900/50 text-orange-400 border-orange-700',
    query: 'bg-cyan-900/50 text-cyan-400 border-cyan-700',
  };
  const cls = colors[type] || 'bg-slate-800 text-slate-400 border-slate-700';

  return (
    <span className={`text-[8px] uppercase px-1.5 py-0.5 rounded border font-bold shrink-0 ${cls}`}>
      {type}
    </span>
  );
}
