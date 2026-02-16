import { useState, useCallback, useMemo, useRef, useEffect, lazy, Suspense } from 'react';
import { graphApi } from '../../api/client';
import { useGraphStore, type SearchResult } from '../../stores/graphStore';
import { useMapStore } from '../../stores/mapStore';
import { useDrilldownStore } from '../../stores/drilldownStore';
import HcpcsTreeBrowser from './HcpcsTreeBrowser';

const QueryBuilder = lazy(() => import('../query/QueryBuilder'));

type SidebarTab = 'search' | 'browse' | 'query';

export default function Sidebar() {
  const [tab, setTab] = useState<SidebarTab>('search');
  const [collapsed, setCollapsed] = useState(false);

  if (collapsed) {
    return (
      <div className="w-8 bg-slate-900 border-r border-slate-700 flex flex-col items-center py-2 gap-2">
        <button
          onClick={() => setCollapsed(false)}
          className="text-slate-400 hover:text-white text-xs"
          title="Expand sidebar"
        >
          &rsaquo;
        </button>
        {/* Vertical tab indicators */}
        {(['search', 'browse', 'query'] as const).map((t) => (
          <button
            key={t}
            onClick={() => { setCollapsed(false); setTab(t); }}
            className={`w-5 h-5 rounded text-[8px] flex items-center justify-center ${
              tab === t ? 'bg-blue-600 text-white' : 'bg-slate-800 text-slate-500 hover:text-white'
            }`}
            title={t}
          >
            {t[0].toUpperCase()}
          </button>
        ))}
      </div>
    );
  }

  return (
    <div className="w-72 bg-slate-900 border-r border-slate-700 flex flex-col">
      {/* Tab header */}
      <div className="flex items-center border-b border-slate-700">
        {([
          { id: 'search' as const, label: 'Search' },
          { id: 'browse' as const, label: 'Browse' },
          { id: 'query' as const, label: 'Query' },
        ]).map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`flex-1 px-2 py-2 text-xs transition-colors ${
              tab === t.id
                ? 'text-white border-b-2 border-blue-500 bg-slate-800/50'
                : 'text-slate-500 hover:text-slate-300'
            }`}
          >
            {t.label}
          </button>
        ))}
        <button
          onClick={() => setCollapsed(true)}
          className="px-2 py-2 text-slate-500 hover:text-white text-xs border-l border-slate-800"
          title="Collapse sidebar"
        >
          &lsaquo;
        </button>
      </div>

      {/* Tab content */}
      <div className="flex-1 overflow-hidden">
        {tab === 'search' && <SearchTab />}
        {tab === 'browse' && <HcpcsTreeBrowser />}
        {tab === 'query' && (
          <Suspense fallback={<div className="text-xs text-slate-400 p-3 animate-pulse">Loading query builder...</div>}>
            <QueryBuilder />
          </Suspense>
        )}
      </div>
    </div>
  );
}

function SearchTab() {
  const [input, setInput] = useState('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [recentSearches, setRecentSearches] = useState<string[]>([]);
  const selectNode = useGraphStore((s) => s.selectNode);
  const setSelectedState = useMapStore((s) => s.setSelectedState);
  const { openProvider, openState, openHcpcs } = useDrilldownStore();
  const debounceTimer = useRef<ReturnType<typeof setTimeout>>();

  const search = useCallback(async (query?: string) => {
    const q = (query || input).trim();
    if (!q) return;
    setSearching(true);
    try {
      const data = await graphApi.search(q, 50);
      setResults(data);
      setRecentSearches((prev) => [q, ...prev.filter((s) => s !== q)].slice(0, 10));
    } finally {
      setSearching(false);
    }
  }, [input]);

  const debouncedSearch = useCallback((q: string) => {
    clearTimeout(debounceTimer.current);
    debounceTimer.current = setTimeout(() => {
      if (q.trim().length >= 2) search(q);
    }, 300);
  }, [search]);

  useEffect(() => {
    return () => clearTimeout(debounceTimer.current);
  }, []);

  const handleResultClick = (r: SearchResult) => {
    // Open in appropriate detail view
    switch (r.entity_type) {
      case 'provider':
        openProvider(r.npi || r.node_id, r.label);
        break;
      case 'state':
        openState(r.state || r.label);
        setSelectedState(r.state || r.label);
        break;
      case 'hcpcs':
        openHcpcs(r.code || r.label, r.label);
        break;
      default:
        selectNode(r.node_id);
    }
  };

  // Group results by type (memoized)
  const grouped = useMemo(() =>
    results.reduce<Record<string, SearchResult[]>>((acc, r) => {
      const type = r.entity_type || 'other';
      if (!acc[type]) acc[type] = [];
      acc[type].push(r);
      return acc;
    }, {}),
  [results]);

  const typeColors: Record<string, string> = {
    provider: 'text-red-400',
    hcpcs: 'text-orange-400',
    state: 'text-green-400',
    domain: 'text-purple-400',
    drug_class: 'text-pink-400',
    cancer_type: 'text-red-300',
  };

  return (
    <div className="flex flex-col h-full">
      {/* Search input */}
      <div className="p-3 border-b border-slate-800">
        <div className="flex gap-1">
          <input
            type="text"
            value={input}
            onChange={(e) => { setInput(e.target.value); debouncedSearch(e.target.value); }}
            onKeyDown={(e) => e.key === 'Enter' && search()}
            placeholder="Search providers, codes, states..."
            className="flex-1 bg-slate-800 border border-slate-700 rounded px-2 py-1.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-blue-500"
          />
          <button
            onClick={() => search()}
            disabled={searching}
            className="px-3 py-1.5 bg-blue-600 text-white text-xs rounded hover:bg-blue-500 disabled:opacity-50"
          >
            {searching ? '...' : 'Go'}
          </button>
        </div>

        {/* Recent searches */}
        {recentSearches.length > 0 && !results.length && (
          <div className="mt-2">
            <span className="text-[9px] text-slate-600 uppercase">Recent</span>
            <div className="flex flex-wrap gap-1 mt-1">
              {recentSearches.slice(0, 5).map((q) => (
                <button
                  key={q}
                  onClick={() => { setInput(q); search(q); }}
                  className="px-2 py-0.5 text-[9px] bg-slate-800 text-slate-400 rounded hover:text-white"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Results */}
      <div className="flex-1 overflow-y-auto">
        {searching && (
          <div className="text-xs text-slate-400 p-3 animate-pulse">Searching graph...</div>
        )}

        {!searching && results.length === 0 && input && (
          <div className="text-xs text-slate-500 p-3">
            Search across 550K+ nodes: providers, HCPCS codes, states, drug classes, domains
          </div>
        )}

        {Object.entries(grouped).map(([type, items]) => (
          <div key={type}>
            <div className="px-3 py-1 bg-slate-800/50 text-[9px] text-slate-500 uppercase tracking-wider sticky top-0">
              {type.replace(/_/g, ' ')} ({items.length})
            </div>
            {items.map((r: SearchResult) => (
              <button
                key={r.node_id}
                onClick={() => handleResultClick(r)}
                className="w-full text-left px-3 py-1.5 hover:bg-slate-800/50 border-b border-slate-800/30"
              >
                <div className="flex items-center gap-2">
                  <span className={`text-[8px] font-bold ${typeColors[type] || 'text-slate-400'}`}>
                    {type.slice(0, 4).toUpperCase()}
                  </span>
                  <span className="text-xs text-white truncate flex-1">{r.label}</span>
                  {r.entity_class && r.entity_type === 'provider' && (
                    <span className={`text-[8px] px-1 rounded shrink-0 ${
                      r.entity_class === 'Organization'
                        ? 'bg-amber-600/20 text-amber-400'
                        : 'bg-sky-600/20 text-sky-400'
                    }`}>
                      {r.entity_class === 'Organization' ? 'ORG' : 'IND'}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2 mt-0.5 pl-8">
                  {r.provider_type && r.entity_type === 'provider' && (
                    <span className="text-[9px] text-slate-500">{r.provider_type}</span>
                  )}
                  {r.city && <span className="text-[9px] text-slate-600">{r.city}</span>}
                  {r.state && <span className="text-[9px] text-slate-500">{r.state}</span>}
                  {r.domain && r.entity_type === 'hcpcs' && (
                    <span className="text-[9px] text-purple-400">{r.domain}</span>
                  )}
                  {r.total_paid != null && r.total_paid > 0 && (
                    <span className="text-[9px] text-green-400">
                      ${r.total_paid >= 1e9
                        ? `${(r.total_paid / 1e9).toFixed(1)}B`
                        : r.total_paid >= 1e6
                        ? `${(r.total_paid / 1e6).toFixed(1)}M`
                        : `${(r.total_paid / 1e3).toFixed(0)}K`}
                    </span>
                  )}
                </div>
              </button>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
