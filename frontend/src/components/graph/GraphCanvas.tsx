import { useCallback, useMemo, Component, type ReactNode } from 'react';
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  type NodeTypes,
  type EdgeTypes,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';

import { useGraphStore } from '../../stores/graphStore';
import { useGraphData } from '../../hooks/useGraphData';
import GraphToolbar from './GraphToolbar';
import ProviderNode from './nodes/ProviderNode';
import HcpcsNode from './nodes/HcpcsNode';
import StateNode from './nodes/StateNode';
import DomainNode from './nodes/DomainNode';
import DrugClassNode from './nodes/DrugClassNode';
import CancerTypeNode from './nodes/CancerTypeNode';
import MetroNode from './nodes/MetroNode';

// Error boundary for graph rendering errors
class GraphErrorBoundary extends Component<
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
          <div className="text-red-400 text-sm">Graph rendering error</div>
          <div className="text-slate-500 text-xs max-w-md text-center">
            {this.state.error?.message || 'An unexpected error occurred'}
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

const nodeTypes: NodeTypes = {
  providerNode: ProviderNode,
  hcpcsNode: HcpcsNode,
  stateNode: StateNode,
  domainNode: DomainNode,
  drugClassNode: DrugClassNode,
  cancerTypeNode: CancerTypeNode,
  metroNode: MetroNode,
  providerTypeNode: ProviderNode,
};

export default function GraphCanvas() {
  const { nodes, edges, loading, error, selectNode, totalNodes } = useGraphStore();
  useGraphData();

  const onNodeClick = useCallback(
    (_: any, node: any) => selectNode(node.id),
    [selectNode],
  );

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full bg-slate-950">
        <div className="text-slate-400 animate-pulse">Loading graph...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full bg-slate-950">
        <div className="text-red-400">Error: {error}</div>
      </div>
    );
  }

  return (
    <GraphErrorBoundary>
    <div className="h-full w-full relative">
      <GraphToolbar />
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodeClick={onNodeClick}
        fitView
        minZoom={0.1}
        maxZoom={4}
        defaultEdgeOptions={{ type: 'smoothstep' }}
      >
        <Background color="#334155" gap={20} />
        <Controls className="!bg-slate-800 !border-slate-700" />
        <MiniMap
          className="!bg-slate-900 !border-slate-700"
          nodeColor={(node) => {
            const et = node.data?.entityType;
            if (et === 'provider') {
              const pt = node.data?.provider_type;
              if (pt === 'Oncology') return '#B41E1E';
              if (pt === 'Primary Care') return '#003366';
              if (pt === 'Behavioral Health') return '#6A5ACD';
              return '#808080';
            }
            if (et === 'hcpcs') return '#FF8C00';
            if (et === 'state') return '#2E8B57';
            if (et === 'domain') return '#9B59B6';
            if (et === 'drug_class') return '#FF6347';
            return '#64748b';
          }}
        />
      </ReactFlow>

      {/* Node count badge */}
      <div className="absolute bottom-4 left-4 px-2 py-1 bg-slate-800/90 rounded text-xs text-slate-400">
        {nodes.length} / {totalNodes} nodes
      </div>
    </div>
    </GraphErrorBoundary>
  );
}
