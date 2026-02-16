import { create } from 'zustand';

export interface ViewState {
  longitude: number;
  latitude: number;
  zoom: number;
  pitch: number;
  bearing: number;
}

/** Per-state aggregate metrics returned by the /map/states endpoint */
export interface StateData {
  total_paid: number;
  total_claims: number;
  total_beneficiaries: number;
  provider_count: number;
  [key: string]: number;
}

/** Provider record returned by the /map/providers endpoint */
export interface ProviderData {
  npi: string;
  provider_name?: string;
  provider_type?: string;
  state?: string;
  total_paid: number;
  total_claims?: number;
  total_beneficiaries?: number;
}

/** Billing arc record returned by the /map/arcs endpoint */
export interface ArcData {
  billing_state: string;
  servicing_state: string;
  total_paid: number;
  total_claims?: number;
}

interface MapState {
  viewState: ViewState;
  layers: {
    choropleth: boolean;
    scatter: boolean;
    arcs: boolean;
    hexbin: boolean;
  };
  metric: string;
  selectedState: string | null;
  stateData: Record<string, StateData> | null;
  providerData: ProviderData[];
  arcData: ArcData[];

  setViewState: (viewState: ViewState) => void;
  toggleLayer: (layer: keyof MapState['layers']) => void;
  setMetric: (metric: string) => void;
  setSelectedState: (state: string | null) => void;
  setStateData: (data: Record<string, StateData> | null) => void;
  setProviderData: (data: ProviderData[]) => void;
  setArcData: (data: ArcData[]) => void;
}

export const useMapStore = create<MapState>((set) => ({
  viewState: {
    longitude: -98.5795,
    latitude: 39.8283,
    zoom: 4,
    pitch: 0,
    bearing: 0,
  },
  layers: {
    choropleth: true,
    scatter: false,
    arcs: false,
    hexbin: false,
  },
  metric: 'spending',
  selectedState: null,
  stateData: null,
  providerData: [],
  arcData: [],

  setViewState: (viewState) => set({ viewState }),
  toggleLayer: (layer) =>
    set((state) => ({
      layers: { ...state.layers, [layer]: !state.layers[layer] },
    })),
  setMetric: (metric) => set({ metric }),
  setSelectedState: (state) => set({ selectedState: state }),
  setStateData: (data) => set({ stateData: data }),
  setProviderData: (data) => set({ providerData: data }),
  setArcData: (data) => set({ arcData: data }),
}));
