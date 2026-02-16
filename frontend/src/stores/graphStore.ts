import { create } from 'zustand';
import type { Node, Edge } from '@xyflow/react';

export interface SearchResult {
  node_id: string;
  label: string;
  entity_type: string;
  entity_class?: string;
  provider_type?: string;
  npi?: string;
  code?: string;
  state?: string;
  city?: string;
  domain?: string;
  total_paid?: number;
}

interface GraphFilters {
  entityTypes: string[];
  minSpending: number;
  state: string | null;
  domain: string | null;
}

interface GraphState {
  nodes: Node[];
  edges: Edge[];
  totalNodes: number;
  totalEdges: number;
  loading: boolean;
  error: string | null;
  selectedNode: string | null;
  filters: GraphFilters;
  searchQuery: string;
  searchResults: SearchResult[];

  setNodes: (nodes: Node[]) => void;
  setEdges: (edges: Edge[]) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  selectNode: (nodeId: string | null) => void;
  setFilters: (filters: Partial<GraphFilters>) => void;
  setSearchQuery: (query: string) => void;
  setSearchResults: (results: SearchResult[]) => void;
  setGraphData: (data: {
    nodes: Node[];
    edges: Edge[];
    total_nodes: number;
    total_edges: number;
  }) => void;
}

export const useGraphStore = create<GraphState>((set) => ({
  nodes: [],
  edges: [],
  totalNodes: 0,
  totalEdges: 0,
  loading: false,
  error: null,
  selectedNode: null,
  filters: {
    entityTypes: [],
    minSpending: 0,
    state: null,
    domain: null,
  },
  searchQuery: '',
  searchResults: [],

  setNodes: (nodes) => set({ nodes }),
  setEdges: (edges) => set({ edges }),
  setLoading: (loading) => set({ loading }),
  setError: (error) => set({ error }),
  selectNode: (nodeId) => set({ selectedNode: nodeId }),
  setFilters: (filters) =>
    set((state) => ({ filters: { ...state.filters, ...filters } })),
  setSearchQuery: (searchQuery) => set({ searchQuery }),
  setSearchResults: (searchResults) => set({ searchResults }),
  setGraphData: (data) =>
    set({
      nodes: data.nodes,
      edges: data.edges,
      totalNodes: data.total_nodes,
      totalEdges: data.total_edges,
    }),
}));
