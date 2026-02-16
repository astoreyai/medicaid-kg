import { useEffect, useState, useCallback, useMemo } from 'react';
import { Map as MapGL } from 'react-map-gl/maplibre';
import DeckGL from '@deck.gl/react';
import { GeoJsonLayer } from '@deck.gl/layers';
import { ScatterplotLayer } from '@deck.gl/layers';
import { ArcLayer } from '@deck.gl/layers';
import type { PickingInfo, Layer } from '@deck.gl/core';
import type { Feature, FeatureCollection, Geometry } from 'geojson';
import 'maplibre-gl/dist/maplibre-gl.css';

import { useMapStore } from '../../stores/mapStore';
import type { ViewState, StateData, ProviderData, ArcData } from '../../stores/mapStore';
import { mapApi } from '../../api/client';
import MapControls, { getMetricField, getMetricLabel } from './MapControls';
import { STATE_ABBREV } from '../../lib/stateAbbrev';
import { useDrilldownStore } from '../../stores/drilldownStore';

/** GeoJSON feature with enriched state properties */
interface StateFeatureProperties {
  name: string;
  abbrev?: string;
  [key: string]: unknown;
}
type StateFeature = Feature<Geometry, StateFeatureProperties>;

const INITIAL_VIEW = {
  longitude: -98.5795,
  latitude: 39.8283,
  zoom: 4,
  pitch: 30,
  bearing: 0,
};

// Dark basemap from Carto - free, no API key needed
const MAP_STYLE = 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json';

function formatValue(val: number, metricId: string): string {
  if (metricId === 'providers' || metricId === 'beneficiaries' || metricId === 'claims') {
    if (val >= 1e6) return `${(val / 1e6).toFixed(1)}M`;
    if (val >= 1e3) return `${(val / 1e3).toFixed(0)}K`;
    return val.toLocaleString();
  }
  if (val >= 1e9) return `$${(val / 1e9).toFixed(2)}B`;
  if (val >= 1e6) return `$${(val / 1e6).toFixed(1)}M`;
  if (val >= 1e3) return `$${(val / 1e3).toFixed(0)}K`;
  return `$${val.toFixed(0)}`;
}

// Color ramp: dark blue → cyan → yellow → red
function spendingColor(val: number, max: number): [number, number, number, number] {
  if (max === 0) return [30, 30, 60, 180];
  const t = Math.pow(val / max, 0.4); // power scale for better distribution
  if (t < 0.25) return [20 + t * 4 * 40, 20 + t * 4 * 80, 80 + t * 4 * 120, 200];
  if (t < 0.5) {
    const s = (t - 0.25) * 4;
    return [60 + s * 40, 100 + s * 155, 200 - s * 50, 210];
  }
  if (t < 0.75) {
    const s = (t - 0.5) * 4;
    return [100 + s * 155, 255 - s * 55, 150 - s * 100, 220];
  }
  const s = (t - 0.75) * 4;
  return [255, 200 - s * 150, 50 - s * 50, 230];
}

interface TooltipInfo {
  x: number;
  y: number;
  text: string;
}

export default function MapView() {
  const { layers, metric, selectedState, setSelectedState, setStateData } = useMapStore();
  const { openState, openProvider } = useDrilldownStore();
  const [stateData, setLocalStateData] = useState<Record<string, StateData> | null>(null);
  const [geojson, setGeojson] = useState<FeatureCollection | null>(null);
  const [providerData, setProviderData] = useState<ProviderData[]>([]);
  const [arcData, setArcData] = useState<ArcData[]>([]);
  const [viewState, setViewState] = useState(INITIAL_VIEW);
  const [tooltip, setTooltip] = useState<TooltipInfo | null>(null);
  const [loading, setLoading] = useState(true);

  // Load GeoJSON on mount
  useEffect(() => {
    fetch('/us-states.json')
      .then(r => r.json())
      .then(setGeojson)
      .catch((err) => console.error('Failed to load GeoJSON:', err));
  }, []);

  // Load state data when metric changes
  useEffect(() => {
    mapApi.states(metric).then((apiData) => {
      setLocalStateData(apiData.states);
      setStateData(apiData);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, [metric, setStateData]);

  // Load providers when a state is selected
  useEffect(() => {
    if (selectedState && layers.scatter) {
      mapApi.providers(selectedState, undefined, 10000).then(setProviderData);
    } else if (layers.scatter && !selectedState) {
      // National view - top providers
      mapApi.providers(undefined, undefined, 5000).then(setProviderData);
    }
  }, [selectedState, layers.scatter]);

  // Load arcs
  useEffect(() => {
    if (layers.arcs) {
      mapApi.arcs(selectedState || undefined).then(setArcData);
    }
  }, [selectedState, layers.arcs]);

  const metricField = getMetricField(metric);
  const metricLabel = getMetricLabel(metric);

  // Compute max value for color scaling
  const maxVal = useMemo(() => {
    if (!stateData) return 0;
    return Math.max(...Object.values(stateData).map((d: StateData) => d[metricField] || 0));
  }, [stateData, metricField]);

  // National total
  const nationalTotal = useMemo(() => {
    if (!stateData) return 0;
    return Object.values(stateData).reduce((sum: number, d: StateData) => sum + (d[metricField] || 0), 0);
  }, [stateData, metricField]);

  // Enrich GeoJSON with spending data
  const enrichedGeo = useMemo(() => {
    if (!geojson || !stateData) return null;
    return {
      ...geojson,
      features: geojson.features.map((f: Feature) => {
        const props = f.properties;
        const name = props?.name as string | undefined;
        const abbrev = name ? STATE_ABBREV[name] : undefined;
        const data = abbrev ? stateData[abbrev] : null;
        return {
          ...f,
          properties: {
            ...props,
            abbrev,
            ...(data || {}),
          },
        };
      }),
    };
  }, [geojson, stateData]);

  // Build Deck.gl layers
  const deckLayers = useMemo(() => {
    const result: Layer[] = [];

    // 1. State choropleth
    if (layers.choropleth && enrichedGeo) {
      result.push(
        new GeoJsonLayer({
          id: 'states-choropleth',
          data: enrichedGeo,
          pickable: true,
          stroked: true,
          filled: true,
          extruded: false,
          lineWidthMinPixels: 1,
          getFillColor: (f: StateFeature) => {
            const val = (f.properties[metricField] as number) || 0;
            if (selectedState && f.properties.abbrev !== selectedState) {
              // Dim non-selected states
              const c = spendingColor(val, maxVal);
              return [c[0], c[1], c[2], 60];
            }
            return spendingColor(val, maxVal);
          },
          getLineColor: (f: StateFeature) => {
            if (selectedState && f.properties.abbrev === selectedState) {
              return [255, 255, 255, 255];
            }
            return [100, 120, 140, 100];
          },
          getLineWidth: (f: StateFeature) => {
            if (selectedState && f.properties.abbrev === selectedState) return 3;
            return 1;
          },
          lineWidthUnits: 'pixels' as const,
          onClick: (info: PickingInfo<StateFeature>) => {
            const abbrev = info.object?.properties?.abbrev;
            if (abbrev) {
              if (selectedState === abbrev) {
                setSelectedState(null);
              } else {
                setSelectedState(abbrev);
                openState(abbrev);
              }
            }
          },
          onHover: (info: PickingInfo<StateFeature>) => {
            if (info.object) {
              const p = info.object.properties;
              const val = (p[metricField] as number) || 0;
              setTooltip({
                x: info.x,
                y: info.y,
                text: `${p.abbrev || p.name}: ${formatValue(val, metric)}`,
              });
            } else {
              setTooltip(null);
            }
          },
          updateTriggers: {
            getFillColor: [metricField, maxVal, selectedState],
            getLineColor: [selectedState],
            getLineWidth: [selectedState],
          },
        })
      );
    }

    // 2. Provider scatter (when enabled)
    if (layers.scatter && providerData.length > 0) {
      // For now, use state centroids as approximate positions
      // Real positions would come from geocoding
      result.push(
        new ScatterplotLayer({
          id: 'provider-scatter',
          data: providerData,
          pickable: true,
          opacity: 0.6,
          radiusMinPixels: 2,
          radiusMaxPixels: 20,
          getPosition: (d: ProviderData) => {
            // Use state centroid as fallback (real geocoding later)
            const centroid = d.state ? STATE_CENTROIDS[d.state] : undefined;
            if (!centroid) return [0, 0];
            // Jitter within state for visual spread
            const hash = hashNpi(d.npi);
            return [
              centroid[0] + (hash % 200 - 100) / 100 * 1.5,
              centroid[1] + (Math.floor(hash / 200) % 200 - 100) / 100 * 1.0,
            ];
          },
          getRadius: (d: ProviderData) => Math.max(3, Math.log10(d.total_paid || 1) * 2),
          getFillColor: (d: ProviderData) => {
            switch (d.provider_type) {
              case 'Oncology': return [180, 30, 30, 200];
              case 'Primary Care': return [0, 51, 102, 200];
              case 'Behavioral Health': return [106, 90, 205, 200];
              default: return [100, 100, 100, 150];
            }
          },
          radiusUnits: 'pixels' as const,
          onClick: (info: PickingInfo<ProviderData>) => {
            if (info.object?.npi) {
              openProvider(info.object.npi, info.object.provider_name || info.object.npi);
            }
          },
          onHover: (info: PickingInfo<ProviderData>) => {
            if (info.object) {
              const d = info.object;
              setTooltip({
                x: info.x,
                y: info.y,
                text: `${d.provider_name || d.npi}\n${d.provider_type || 'Unknown'} | ${d.state || ''}\n${formatValue(d.total_paid, 'spending')}`,
              });
            } else {
              setTooltip(null);
            }
          },
        })
      );
    }

    // 3. Billing flow arcs (when enabled)
    if (layers.arcs && arcData.length > 0) {
      result.push(
        new ArcLayer({
          id: 'billing-arcs',
          data: arcData.filter((d: ArcData) => {
            const src = STATE_CENTROIDS[d.billing_state];
            const tgt = STATE_CENTROIDS[d.servicing_state];
            return src && tgt && d.billing_state !== d.servicing_state;
          }),
          pickable: true,
          getSourcePosition: (d: ArcData) => STATE_CENTROIDS[d.billing_state] || [0, 0],
          getTargetPosition: (d: ArcData) => STATE_CENTROIDS[d.servicing_state] || [0, 0],
          getSourceColor: [0, 180, 255, 160],
          getTargetColor: [255, 100, 50, 160],
          getWidth: (d: ArcData) => Math.max(1, Math.log10(d.total_paid || 1) - 3),
          widthUnits: 'pixels' as const,
          onHover: (info: PickingInfo<ArcData>) => {
            if (info.object) {
              const d = info.object;
              setTooltip({
                x: info.x,
                y: info.y,
                text: `${d.billing_state} → ${d.servicing_state}\n${formatValue(d.total_paid, 'spending')} | ${d.total_claims?.toLocaleString()} claims`,
              });
            } else {
              setTooltip(null);
            }
          },
        })
      );
    }

    return result;
  }, [enrichedGeo, layers, metricField, maxVal, selectedState, providerData, arcData, metric]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full bg-slate-950">
        <div className="text-slate-400 animate-pulse">Loading map + data...</div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col bg-slate-950">
      <MapControls />

      {/* Summary bar */}
      <div className="px-4 py-1 bg-slate-900/80 border-b border-slate-800 flex items-center gap-4 text-xs z-10">
        <span className="text-slate-400">{metricLabel}:</span>
        <span className="text-white font-mono">{formatValue(nationalTotal, metric)}</span>
        <span className="text-slate-600">national</span>
        {selectedState && stateData && (
          <>
            <span className="text-blue-400 ml-2">{selectedState}:</span>
            <span className="text-white font-mono">
              {formatValue(stateData[selectedState]?.[metricField] || 0, metric)}
            </span>
            <button
              onClick={() => setSelectedState(null)}
              className="text-slate-500 hover:text-white ml-1"
            >
              &times;
            </button>
          </>
        )}
        <div className="ml-auto flex items-center gap-2">
          {/* Color legend */}
          <span className="text-slate-600">Low</span>
          <div className="flex h-2 w-24 rounded overflow-hidden">
            {[0, 0.15, 0.3, 0.5, 0.7, 0.85, 1].map((t, i) => {
              const c = spendingColor(t * maxVal, maxVal);
              return (
                <div
                  key={i}
                  className="flex-1"
                  style={{ backgroundColor: `rgba(${c[0]},${c[1]},${c[2]},1)` }}
                />
              );
            })}
          </div>
          <span className="text-slate-600">High</span>
        </div>
      </div>

      {/* Deck.gl + MapLibre canvas */}
      <div className="flex-1 relative">
        <DeckGL
          viewState={viewState}
          onViewStateChange={(e) => setViewState(e.viewState as ViewState)}
          controller={true}
          layers={deckLayers}
          getCursor={({ isHovering }: { isHovering: boolean }) => isHovering ? 'pointer' : 'grab'}
        >
          <MapGL mapStyle={MAP_STYLE} />
        </DeckGL>

        {/* Tooltip */}
        {tooltip && (
          <div
            className="absolute pointer-events-none bg-slate-900/95 border border-slate-600 rounded px-3 py-2 text-xs text-white z-50 whitespace-pre-line shadow-xl"
            style={{
              left: tooltip.x + 12,
              top: tooltip.y - 12,
              maxWidth: 300,
            }}
          >
            {tooltip.text}
          </div>
        )}
      </div>
    </div>
  );
}

// Simple hash for consistent jitter (memoized)
const npiHashCache = new Map<string, number>();
function hashNpi(npi: string): number {
  const cached = npiHashCache.get(npi);
  if (cached !== undefined) return cached;
  let h = 0;
  for (let i = 0; i < npi.length; i++) {
    h = ((h << 5) - h + npi.charCodeAt(i)) | 0;
  }
  const result = Math.abs(h);
  npiHashCache.set(npi, result);
  return result;
}

// US state centroids [lon, lat]
const STATE_CENTROIDS: Record<string, [number, number]> = {
  AL: [-86.9, 32.8], AK: [-153.5, 64.2], AZ: [-111.1, 34.0], AR: [-92.2, 34.7],
  CA: [-119.4, 36.8], CO: [-105.8, 39.1], CT: [-72.8, 41.6], DE: [-75.5, 38.9],
  DC: [-77.0, 38.9], FL: [-81.5, 27.7], GA: [-83.5, 32.2], HI: [-155.5, 19.9],
  ID: [-114.7, 44.1], IL: [-89.4, 40.6], IN: [-86.1, 40.3], IA: [-93.1, 41.9],
  KS: [-98.5, 38.5], KY: [-84.3, 37.8], LA: [-92.1, 30.6], ME: [-69.4, 45.3],
  MD: [-76.6, 39.0], MA: [-71.5, 42.4], MI: [-84.5, 44.3], MN: [-94.6, 46.7],
  MS: [-89.7, 32.4], MO: [-91.8, 38.6], MT: [-109.5, 46.9], NE: [-99.9, 41.1],
  NV: [-116.4, 38.8], NH: [-71.6, 43.2], NJ: [-74.4, 40.1], NM: [-105.9, 34.5],
  NY: [-74.2, 43.0], NC: [-79.0, 35.6], ND: [-101.0, 47.5], OH: [-82.9, 40.4],
  OK: [-97.1, 35.0], OR: [-120.6, 43.8], PA: [-77.2, 41.2], PR: [-66.6, 18.2],
  RI: [-71.5, 41.7], SC: [-81.2, 34.0], SD: [-99.4, 43.9], TN: [-86.6, 35.5],
  TX: [-99.9, 31.9], UT: [-111.1, 39.3], VT: [-72.6, 44.0], VA: [-79.4, 37.8],
  WA: [-120.7, 47.7], WV: [-80.5, 38.6], WI: [-89.6, 43.8], WY: [-107.3, 43.1],
  VI: [-64.9, 18.3], GU: [144.8, 13.4], AS: [-170.1, -14.3], MP: [145.7, 15.1],
};
