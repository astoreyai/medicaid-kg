const BASE_URL = '/api';

async function fetchJson(path: string, options?: RequestInit) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
  return res.json();
}

// Graph API
export const graphApi = {
  full: (params?: {
    entity_types?: string;
    min_spending?: number;
    state?: string;
    domain?: string;
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.entity_types) qs.set('entity_types', params.entity_types);
    if (params?.min_spending) qs.set('min_spending', String(params.min_spending));
    if (params?.state) qs.set('state', params.state);
    if (params?.domain) qs.set('domain', params.domain);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    return fetchJson(`/graph/full?${qs}`);
  },

  neighborhood: (nodeId: string, depth = 2) =>
    fetchJson(`/graph/neighborhood/${encodeURIComponent(nodeId)}?depth=${depth}`),

  path: (source: string, target: string) =>
    fetchJson(`/graph/path/${encodeURIComponent(source)}/${encodeURIComponent(target)}`),

  search: (q: string, limit = 20) =>
    fetchJson(`/graph/search?q=${encodeURIComponent(q)}&limit=${limit}`),

  clusters: (resolution = 1.0) =>
    fetchJson(`/graph/clusters?resolution=${resolution}`),

  centrality: (topN = 50) =>
    fetchJson(`/graph/centrality?top_n=${topN}`),

  metrics: () => fetchJson('/graph/metrics'),
};

// Map API
export const mapApi = {
  states: (metric = 'spending') =>
    fetchJson(`/map/states?metric=${metric}`),

  categories: () => fetchJson('/map/categories'),

  providers: (state?: string, year?: string, limit = 5000) => {
    const qs = new URLSearchParams({ limit: String(limit) });
    if (state) qs.set('state', state);
    if (year) qs.set('year', year);
    return fetchJson(`/map/providers?${qs}`);
  },

  arcs: (state?: string, drugClass?: string) => {
    const qs = new URLSearchParams();
    if (state) qs.set('state', state);
    if (drugClass) qs.set('drug_class', drugClass);
    return fetchJson(`/map/arcs?${qs}`);
  },

  hexbin: (domain?: string) => {
    const qs = new URLSearchParams();
    if (domain) qs.set('domain', domain);
    return fetchJson(`/map/hexbin?${qs}`);
  },

  timeline: (state?: string, metric = 'spending') => {
    const qs = new URLSearchParams({ metric });
    if (state) qs.set('state', state);
    return fetchJson(`/map/timeline?${qs}`);
  },
};

// Drilldown API
export const drilldownApi = {
  provider: (npi: string) => fetchJson(`/drilldown/provider/${npi}`),
  providerTimeline: (npi: string) => fetchJson(`/drilldown/provider/${npi}/timeline`),
  servicingProvider: (npi: string) => fetchJson(`/drilldown/servicing/${npi}`),
  billingFlows: (npi: string, direction: 'outgoing' | 'incoming' = 'outgoing') =>
    fetchJson(`/drilldown/provider/${npi}/billing-flows?direction=${direction}`),
  hcpcs: (code: string) => fetchJson(`/drilldown/hcpcs/${code}`),
  hcpcsTree: (prefix = '') => fetchJson(`/drilldown/hcpcs-tree?prefix=${encodeURIComponent(prefix)}`),
  topProviders: (params?: { provider_type?: string; state?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params?.provider_type) qs.set('provider_type', params.provider_type);
    if (params?.state) qs.set('state', params.state);
    if (params?.limit) qs.set('limit', String(params.limit));
    return fetchJson(`/drilldown/top-providers?${qs}`);
  },
  stateDomain: (state: string, domain: string) =>
    fetchJson(`/drilldown/state/${state}/domain/${domain}`),
};

// Query Builder API
export const queryApi = {
  execute: (params: {
    billing_state?: string[];
    servicing_state?: string[];
    provider_type?: string[];
    entity_class?: string[];
    hcpcs_prefix?: string;
    hcpcs_codes?: string[];
    year_min?: string;
    year_max?: string;
    spending_min?: number;
    spending_max?: number;
    npi?: string;
    group_by?: string[];
    sort_by?: string;
    sort_desc?: boolean;
    limit?: number;
  }) =>
    fetchJson('/query/execute', {
      method: 'POST',
      body: JSON.stringify(params),
    }),

  dimensions: () => fetchJson('/query/dimensions'),
};

// Stats API
export const statsApi = {
  kpis: () => fetchJson('/stats/kpis'),
  typology: () => fetchJson('/stats/typology'),
};

// Agent API
export const agentApi = {
  personas: () => fetchJson('/agent/personas'),

  query: async function* (query: string, persona: string) {
    const res = await fetch(`${BASE_URL}/agent/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, persona }),
    });

    if (!res.ok) {
      throw new Error(`Agent API error: ${res.status} ${res.statusText}`);
    }

    const reader = res.body?.getReader();
    const decoder = new TextDecoder();
    if (!reader) return;

    let buffer = '';
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data === '[DONE]') return;
          try {
            yield JSON.parse(data);
          } catch (e) {
            console.warn('SSE JSON parse error:', e, 'data:', data);
          }
        }
      }
    }
  },

  pipeline: (pipeline: string, params?: Record<string, unknown>) =>
    fetchJson(`/agent/statistical/${pipeline}`, {
      method: 'POST',
      body: JSON.stringify({ pipeline, params }),
    }),
};
