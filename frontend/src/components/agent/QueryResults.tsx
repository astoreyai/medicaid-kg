import { useDrilldownStore } from '../../stores/drilldownStore';

import type { QueryResult } from '../../stores/drilldownStore';

interface QueryResultsProps {
  result: QueryResult;
}

export default function QueryResults({ result }: QueryResultsProps) {
  const { openProvider, openHcpcs } = useDrilldownStore();
  if (result.error) {
    return <div className="text-red-400 text-xs">{result.error}</div>;
  }

  if (!result.rows || result.rows.length === 0) {
    return <div className="text-slate-500 text-xs">No results</div>;
  }

  const columns = result.columns || Object.keys(result.rows[0]);

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-[10px]">
        <thead>
          <tr className="border-b border-slate-700">
            {columns.map((col) => (
              <th
                key={col}
                className="text-left px-2 py-1 text-slate-400 font-medium"
              >
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {result.rows.slice(0, 20).map((row, i) => {
            const npi = row.npi || row.billing_npi || row.servicing_npi || row.BILLING_PROVIDER_NPI_NUM || row.SERVICING_PROVIDER_NPI_NUM;
            const hcpcs = row.hcpcs_code || row.HCPCS_CODE;
            const isClickable = !!(npi || hcpcs);
            return (
              <tr
                key={i}
                className={`border-b border-slate-800 hover:bg-slate-800/50 ${isClickable ? 'cursor-pointer' : ''}`}
                onClick={() => {
                  if (npi) openProvider(String(npi), String(row.provider_name || npi));
                  else if (hcpcs) openHcpcs(String(hcpcs), String(hcpcs));
                }}
              >
                {columns.map((col) => (
                  <td key={col} className={`px-2 py-0.5 ${isClickable ? 'text-blue-300' : 'text-slate-300'}`}>
                    {formatValue(row[col])}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
      {result.truncated && (
        <div className="text-[9px] text-slate-500 mt-1">
          Showing {Math.min(20, result.rows.length)} of {result.row_count}+ rows
        </div>
      )}
    </div>
  );
}

function formatValue(val: unknown): string {
  if (val === null || val === undefined) return '-';
  if (typeof val === 'number') {
    if (val > 1e9) return `$${(val / 1e9).toFixed(2)}B`;
    if (val > 1e6) return `$${(val / 1e6).toFixed(2)}M`;
    if (val > 1e3) return val.toLocaleString();
    return String(val);
  }
  return String(val);
}
