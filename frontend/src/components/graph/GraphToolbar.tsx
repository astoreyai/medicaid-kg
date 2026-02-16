import { useGraphStore } from '../../stores/graphStore';

const ENTITY_TYPES = [
  { id: 'provider', label: 'Providers', color: '#B41E1E' },
  { id: 'hcpcs', label: 'HCPCS', color: '#FF8C00' },
  { id: 'state', label: 'States', color: '#2E8B57' },
  { id: 'domain', label: 'Domains', color: '#9B59B6' },
  { id: 'drug_class', label: 'Drug Class', color: '#FF6347' },
  { id: 'cancer_type', label: 'Cancer', color: '#E74C3C' },
];

/**
 * Floating toolbar overlay for graph view.
 * Shows entity type filters and spending threshold.
 */
export default function GraphToolbar() {
  const { filters, setFilters } = useGraphStore();

  const toggleEntityType = (type: string) => {
    const current = filters.entityTypes;
    const next = current.includes(type)
      ? current.filter((t) => t !== type)
      : [...current, type];
    setFilters({ entityTypes: next });
  };

  return (
    <div className="absolute top-3 left-3 z-20 flex flex-col gap-2 bg-slate-900/90 backdrop-blur-sm rounded-lg border border-slate-700 p-2">
      {/* Entity type toggles */}
      <div className="flex flex-wrap gap-1">
        {ENTITY_TYPES.map((et) => (
          <button
            key={et.id}
            onClick={() => toggleEntityType(et.id)}
            className={`px-2 py-0.5 text-[10px] rounded-full border transition-colors ${
              filters.entityTypes.includes(et.id) || filters.entityTypes.length === 0
                ? 'text-white'
                : 'text-slate-500 opacity-50'
            }`}
            style={{
              borderColor: et.color,
              backgroundColor:
                filters.entityTypes.includes(et.id) || filters.entityTypes.length === 0
                  ? `${et.color}33`
                  : 'transparent',
            }}
          >
            {et.label}
          </button>
        ))}
      </div>

      {/* Min spending */}
      <div className="flex items-center gap-2">
        <span className="text-[9px] text-slate-500">
          Min: ${(filters.minSpending / 1e6).toFixed(1)}M
        </span>
        <input
          type="range"
          min={0}
          max={10000000}
          step={100000}
          value={filters.minSpending}
          onChange={(e) => setFilters({ minSpending: Number(e.target.value) })}
          className="flex-1 h-1"
        />
      </div>
    </div>
  );
}
