import { useState, lazy, Suspense, useEffect, Component, type ReactNode } from 'react';
import Sidebar from './components/sidebar/Sidebar';
import DetailPanel from './components/detail/DetailPanel';
import NodeDetailBridge from './components/graph/NodeDetailPanel';
import { useGraphStore } from './stores/graphStore';
import { useMapStore } from './stores/mapStore';
import { useDrilldownStore } from './stores/drilldownStore';
import { statsApi } from './api/client';

// Lazy-load heavy views (deck.gl = 400KB, maplibre = 800KB, react-flow = 200KB)
const GraphCanvas = lazy(() => import('./components/graph/GraphCanvas'));
const MapView = lazy(() => import('./components/map/MapView'));
const AgentChat = lazy(() => import('./components/agent/AgentChat'));

type ViewMode = 'graph' | 'map' | 'split';

interface KpiData {
  total_nodes: number;
  total_edges: number;
  total_providers: number;
  total_hcpcs: number;
  total_states: number;
  total_spending: number;
}

// Error boundary for lazy-loaded components
class ViewErrorBoundary extends Component<
  { children: ReactNode },
  { hasError: boolean; error: Error | null }
> {
  constructor(props: { children: ReactNode }) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, error };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex flex-col items-center justify-center h-full bg-slate-950 gap-3">
          <div className="text-red-400 text-sm">Something went wrong</div>
          <div className="text-slate-500 text-xs max-w-md text-center">
            {this.state.error?.message || 'An unexpected error occurred while loading the view'}
          </div>
          <button
            onClick={() => this.setState({ hasError: false, error: null })}
            className="px-3 py-1 text-xs bg-slate-800 text-slate-300 rounded hover:bg-slate-700"
          >
            Retry
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

const ViewSpinner = () => (
  <div className="flex items-center justify-center h-full bg-slate-950">
    <div className="text-slate-400 animate-pulse text-sm">Loading view...</div>
  </div>
);

export default function App() {
  const [view, setView] = useState<ViewMode>('map');
  const [chatOpen, setChatOpen] = useState(false);
  const [kpis, setKpis] = useState<KpiData | null>(null);
  const drilldownType = useDrilldownStore((s) => s.type);

  // Cross-filtering: sync map state selection to graph filter
  const selectedState = useMapStore((s) => s.selectedState);
  const setGraphFilters = useGraphStore((s) => s.setFilters);

  useEffect(() => {
    setGraphFilters({ state: selectedState });
  }, [selectedState, setGraphFilters]);

  // Load KPIs for header
  useEffect(() => {
    statsApi.kpis().then(setKpis).catch(() => {});
  }, []);

  return (
    <div className="flex flex-col h-screen bg-slate-950">
      {/* Top bar */}
      <header className="flex items-center justify-between px-4 py-2 bg-slate-900 border-b border-slate-700 shrink-0">
        <div className="flex items-center gap-3">
          <h1 className="text-lg font-bold text-white">HHS Knowledge Graph</h1>
          <span className="text-xs text-slate-400">
            Medicaid Provider Spending
            {kpis && (
              <> | {kpis.total_nodes?.toLocaleString()} entities | {kpis.total_edges?.toLocaleString()} relationships</>
            )}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {/* View switcher */}
          <div className="flex bg-slate-800 rounded-lg p-0.5">
            {(['map', 'graph', 'split'] as const).map((v) => (
              <button
                key={v}
                onClick={() => setView(v)}
                className={`px-3 py-1 text-xs rounded-md transition-colors ${
                  view === v
                    ? 'bg-blue-600 text-white'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                {v.charAt(0).toUpperCase() + v.slice(1)}
              </button>
            ))}
          </div>

          <button
            onClick={() => setChatOpen(!chatOpen)}
            className={`px-3 py-1 text-xs rounded-lg transition-colors ${
              chatOpen
                ? 'bg-purple-600 text-white'
                : 'bg-slate-800 text-slate-400 hover:text-white'
            }`}
          >
            Agent
          </button>
        </div>
      </header>

      {/* Main content */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left sidebar: Search / Browse / Query Builder */}
        <Sidebar />

        {/* Canvas area */}
        <div className="flex-1 relative">
          <ViewErrorBoundary>
            <Suspense fallback={<ViewSpinner />}>
              {view === 'map' && <MapView />}
              {view === 'graph' && <GraphCanvas />}
              {view === 'split' && (
                <div className="flex h-full">
                  <div className="w-1/2 border-r border-slate-700">
                    <GraphCanvas />
                  </div>
                  <div className="w-1/2">
                    <MapView />
                  </div>
                </div>
              )}
            </Suspense>
          </ViewErrorBoundary>
        </div>

        {/* Bridge: graph node selection → drilldown store */}
        <NodeDetailBridge />

        {/* Right detail panel */}
        <DetailPanel />

        {/* Agent chat */}
        {chatOpen && (
          <ViewErrorBoundary>
            <Suspense fallback={<ViewSpinner />}>
              <AgentChat onClose={() => setChatOpen(false)} />
            </Suspense>
          </ViewErrorBoundary>
        )}
      </div>
    </div>
  );
}
