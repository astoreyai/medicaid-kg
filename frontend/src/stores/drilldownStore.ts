import { create } from 'zustand';

export type DrilldownType = 'provider' | 'state' | 'hcpcs' | 'query' | null;

export interface QueryResult {
  columns?: string[];
  rows?: Record<string, unknown>[];
  row_count?: number;
  truncated?: boolean;
  error?: string;
  sql?: string;
}

interface DrilldownState {
  type: DrilldownType;
  id: string | null;        // NPI, state abbrev, or HCPCS code
  label: string | null;
  queryResult: QueryResult | null;   // Query builder results

  openProvider: (npi: string, name?: string) => void;
  openState: (abbrev: string) => void;
  openHcpcs: (code: string, label?: string) => void;
  openQueryResult: (result: QueryResult) => void;
  close: () => void;
}

export const useDrilldownStore = create<DrilldownState>((set) => ({
  type: null,
  id: null,
  label: null,
  queryResult: null,

  openProvider: (npi, name) =>
    set({ type: 'provider', id: npi, label: name || npi, queryResult: null }),
  openState: (abbrev) =>
    set({ type: 'state', id: abbrev, label: abbrev, queryResult: null }),
  openHcpcs: (code, label) =>
    set({ type: 'hcpcs', id: code, label: label || code, queryResult: null }),
  openQueryResult: (result) =>
    set({ type: 'query', id: null, label: 'Query Results', queryResult: result }),
  close: () =>
    set({ type: null, id: null, label: null, queryResult: null }),
}));
