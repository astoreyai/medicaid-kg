import { useState, useEffect, useCallback } from 'react';
import { queryApi } from '../../api/client';
import { useDrilldownStore } from '../../stores/drilldownStore';
import QueryResults from '../agent/QueryResults';

interface Dimensions {
  states: string[];
  years: string[];
  provider_types: string[];
  entity_classes: string[];
  group_by_options: { id: string; label: string }[];
  sort_options: string[];
  hcpcs_prefixes: { prefix: string; count: number; spending: number }[];
}

export default function QueryBuilder() {
  const [dims, setDims] = useState<Dimensions | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [showSql, setShowSql] = useState(false);
  const openQueryResult = useDrilldownStore((s) => s.openQueryResult);

  // Filter state
  const [billingStates, setBillingStates] = useState<string[]>([]);
  const [servicingStates, setServicingStates] = useState<string[]>([]);
  const [providerTypes, setProviderTypes] = useState<string[]>([]);
  const [entityClasses, setEntityClasses] = useState<string[]>([]);
  const [hcpcsPrefix, setHcpcsPrefix] = useState('');
  const [yearMin, setYearMin] = useState('');
  const [yearMax, setYearMax] = useState('');
  const [groupBy, setGroupBy] = useState<string[]>(['billing_state']);
  const [sortBy, setSortBy] = useState('total_paid');
  const [limit, setLimit] = useState(100);

  useEffect(() => {
    queryApi.dimensions().then(setDims);
  }, []);

  const executeQuery = useCallback(async () => {
    setLoading(true);
    try {
      const params: any = {
        group_by: groupBy,
        sort_by: sortBy,
        sort_desc: true,
        limit,
      };
      if (billingStates.length) params.billing_state = billingStates;
      if (servicingStates.length) params.servicing_state = servicingStates;
      if (providerTypes.length) params.provider_type = providerTypes;
      if (entityClasses.length) params.entity_class = entityClasses;
      if (hcpcsPrefix) params.hcpcs_prefix = hcpcsPrefix;
      if (yearMin) params.year_min = yearMin;
      if (yearMax) params.year_max = yearMax;

      const res = await queryApi.execute(params);
      setResult(res);
      if (res.rows && res.rows.length > 0) {
        openQueryResult(res);
      }
    } finally {
      setLoading(false);
    }
  }, [billingStates, servicingStates, providerTypes, entityClasses, hcpcsPrefix, yearMin, yearMax, groupBy, sortBy, limit, openQueryResult]);

  const toggleInArray = (arr: string[], val: string, setter: (v: string[]) => void) => {
    setter(arr.includes(val) ? arr.filter((v) => v !== val) : [...arr, val]);
  };

  const toggleGroupBy = (id: string) => {
    setGroupBy((prev) => prev.includes(id) ? prev.filter((g) => g !== id) : [...prev, id]);
  };

  const clearAll = () => {
    setBillingStates([]);
    setServicingStates([]);
    setProviderTypes([]);
    setEntityClasses([]);
    setHcpcsPrefix('');
    setYearMin('');
    setYearMax('');
    setGroupBy(['billing_state']);
    setSortBy('total_paid');
    setLimit(100);
    setResult(null);
  };

  if (!dims) return <div className="text-slate-400 text-xs p-3 animate-pulse">Loading dimensions...</div>;

  return (
    <div className="flex flex-col h-full overflow-y-auto">
      <div className="p-3 space-y-3">
        {/* Group By */}
        <Section title="Group By">
          <div className="flex flex-wrap gap-1">
            {dims.group_by_options.map((opt) => (
              <button
                key={opt.id}
                onClick={() => toggleGroupBy(opt.id)}
                className={`px-2 py-0.5 text-[10px] rounded border transition-colors ${
                  groupBy.includes(opt.id)
                    ? 'border-cyan-500 bg-cyan-900/30 text-cyan-400'
                    : 'border-slate-700 text-slate-500 hover:text-slate-300'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </Section>

        {/* Billing State */}
        <Section title="Billing State">
          <div className="flex flex-wrap gap-0.5 max-h-24 overflow-y-auto">
            {dims.states.filter(s => s && s.length === 2).slice(0, 55).map((s) => (
              <button
                key={s}
                onClick={() => toggleInArray(billingStates, s, setBillingStates)}
                className={`px-1.5 py-0.5 text-[9px] rounded transition-colors ${
                  billingStates.includes(s)
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-800 text-slate-500 hover:text-slate-300'
                }`}
              >
                {s}
              </button>
            ))}
          </div>
          {billingStates.length > 0 && (
            <button onClick={() => setBillingStates([])} className="text-[9px] text-slate-500 hover:text-white mt-1">
              Clear ({billingStates.length})
            </button>
          )}
        </Section>

        {/* Provider Type */}
        <Section title="Provider Type">
          <div className="flex flex-wrap gap-1">
            {dims.provider_types.map((pt) => (
              <button
                key={pt}
                onClick={() => toggleInArray(providerTypes, pt, setProviderTypes)}
                className={`px-2 py-0.5 text-[10px] rounded border transition-colors ${
                  providerTypes.includes(pt)
                    ? 'border-amber-500 bg-amber-900/30 text-amber-400'
                    : 'border-slate-700 text-slate-500 hover:text-slate-300'
                }`}
              >
                {pt}
              </button>
            ))}
          </div>
        </Section>

        {/* Entity Class (Org/Individual) */}
        <Section title="Entity Class">
          <div className="flex flex-wrap gap-1">
            {(dims.entity_classes || ['Individual', 'Organization']).map((ec) => (
              <button
                key={ec}
                onClick={() => toggleInArray(entityClasses, ec, setEntityClasses)}
                className={`px-2 py-0.5 text-[10px] rounded border transition-colors ${
                  entityClasses.includes(ec)
                    ? ec === 'Organization'
                      ? 'border-amber-500 bg-amber-900/30 text-amber-400'
                      : 'border-sky-500 bg-sky-900/30 text-sky-400'
                    : 'border-slate-700 text-slate-500 hover:text-slate-300'
                }`}
              >
                {ec}
              </button>
            ))}
          </div>
        </Section>

        {/* HCPCS Prefix */}
        <Section title="HCPCS Prefix">
          <div className="flex gap-1">
            <input
              type="text"
              value={hcpcsPrefix}
              onChange={(e) => setHcpcsPrefix(e.target.value.toUpperCase())}
              placeholder="e.g. J9, 992, T10..."
              maxLength={5}
              className="flex-1 bg-slate-800 border border-slate-700 rounded px-2 py-1 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-blue-500"
            />
          </div>
          {/* Quick prefix buttons */}
          <div className="flex flex-wrap gap-0.5 mt-1">
            {dims.hcpcs_prefixes.slice(0, 10).map((p) => (
              <button
                key={p.prefix}
                onClick={() => setHcpcsPrefix(p.prefix)}
                className={`px-1.5 py-0.5 text-[9px] rounded transition-colors ${
                  hcpcsPrefix === p.prefix
                    ? 'bg-orange-600 text-white'
                    : 'bg-slate-800 text-slate-500 hover:text-slate-300'
                }`}
                title={`${p.count} codes, $${(p.spending / 1e9).toFixed(0)}B`}
              >
                {p.prefix}
              </button>
            ))}
          </div>
        </Section>

        {/* Year Range */}
        <Section title="Year Range">
          <div className="flex gap-2 items-center">
            <select
              value={yearMin}
              onChange={(e) => setYearMin(e.target.value)}
              className="bg-slate-800 border border-slate-700 rounded px-2 py-0.5 text-xs text-white"
            >
              <option value="">From</option>
              {dims.years.map((y) => (
                <option key={y} value={y}>{y}</option>
              ))}
            </select>
            <span className="text-slate-500 text-xs">to</span>
            <select
              value={yearMax}
              onChange={(e) => setYearMax(e.target.value)}
              className="bg-slate-800 border border-slate-700 rounded px-2 py-0.5 text-xs text-white"
            >
              <option value="">To</option>
              {dims.years.map((y) => (
                <option key={y} value={y}>{y}</option>
              ))}
            </select>
          </div>
        </Section>

        {/* Sort & Limit */}
        <Section title="Sort & Limit">
          <div className="flex gap-2">
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="flex-1 bg-slate-800 border border-slate-700 rounded px-2 py-0.5 text-xs text-white"
            >
              {dims.sort_options.map((s) => (
                <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>
              ))}
            </select>
            <select
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
              className="bg-slate-800 border border-slate-700 rounded px-2 py-0.5 text-xs text-white"
            >
              {[25, 50, 100, 200, 500].map((n) => (
                <option key={n} value={n}>{n} rows</option>
              ))}
            </select>
          </div>
        </Section>

        {/* Execute / Clear */}
        <div className="flex gap-2">
          <button
            onClick={executeQuery}
            disabled={loading}
            className="flex-1 px-3 py-2 bg-blue-600 text-white text-xs rounded hover:bg-blue-500 disabled:opacity-50 font-medium"
          >
            {loading ? 'Querying 227M rows...' : 'Run Query'}
          </button>
          <button
            onClick={clearAll}
            className="px-3 py-2 bg-slate-800 text-slate-400 text-xs rounded hover:text-white border border-slate-700"
          >
            Clear
          </button>
        </div>

        {/* Active filters summary */}
        <FilterSummary
          billingStates={billingStates}
          providerTypes={providerTypes}
          entityClasses={entityClasses}
          hcpcsPrefix={hcpcsPrefix}
          yearMin={yearMin}
          yearMax={yearMax}
          groupBy={groupBy}
        />
      </div>

      {/* Results */}
      {result && (
        <div className="border-t border-slate-700 p-3">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[10px] text-slate-500 uppercase">
              {result.error ? 'Error' : `${result.row_count} rows`}
            </span>
            {result.sql && (
              <button
                onClick={() => setShowSql(!showSql)}
                className="text-[9px] text-slate-500 hover:text-cyan-400"
              >
                {showSql ? 'Hide SQL' : 'Show SQL'}
              </button>
            )}
          </div>
          {showSql && result.sql && (
            <pre className="text-[9px] text-cyan-400/70 bg-slate-950 p-2 rounded mb-2 overflow-x-auto whitespace-pre-wrap">
              {result.sql}
            </pre>
          )}
          <QueryResults result={result} />
        </div>
      )}
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="text-[10px] text-slate-500 uppercase tracking-wider">{title}</label>
      <div className="mt-1">{children}</div>
    </div>
  );
}

function FilterSummary({
  billingStates,
  providerTypes,
  entityClasses,
  hcpcsPrefix,
  yearMin,
  yearMax,
  groupBy,
}: {
  billingStates: string[];
  providerTypes: string[];
  entityClasses: string[];
  hcpcsPrefix: string;
  yearMin: string;
  yearMax: string;
  groupBy: string[];
}) {
  const parts: string[] = [];
  if (billingStates.length) parts.push(`States: ${billingStates.join(', ')}`);
  if (providerTypes.length) parts.push(`Types: ${providerTypes.join(', ')}`);
  if (entityClasses.length) parts.push(`Entity: ${entityClasses.join(', ')}`);
  if (hcpcsPrefix) parts.push(`HCPCS: ${hcpcsPrefix}*`);
  if (yearMin || yearMax) parts.push(`Years: ${yearMin || '2018'}-${yearMax || '2024'}`);
  parts.push(`Grouped by: ${groupBy.join(', ')}`);

  if (parts.length <= 1) return null;

  return (
    <div className="text-[9px] text-slate-600 bg-slate-900/50 rounded p-2 space-y-0.5">
      {parts.map((p, i) => (
        <div key={i}>{p}</div>
      ))}
    </div>
  );
}
