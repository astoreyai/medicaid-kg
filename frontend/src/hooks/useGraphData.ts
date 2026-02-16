import { useEffect, useCallback } from 'react';
import { useGraphStore } from '../stores/graphStore';
import { graphApi } from '../api/client';

export function useGraphData() {
  const { filters, setGraphData, setLoading, setError } = useGraphStore();

  const loadGraph = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await graphApi.full({
        entity_types: filters.entityTypes.length > 0
          ? filters.entityTypes.join(',')
          : undefined,
        min_spending: filters.minSpending || undefined,
        state: filters.state || undefined,
        domain: filters.domain || undefined,
        limit: 500,
      });
      setGraphData(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [filters, setGraphData, setLoading, setError]);

  useEffect(() => {
    loadGraph();
  }, [loadGraph]);

  return { reload: loadGraph };
}

export function useNeighborhood() {
  const { setGraphData, setLoading, setError } = useGraphStore();

  const loadNeighborhood = useCallback(async (nodeId: string, depth = 2) => {
    setLoading(true);
    setError(null);
    try {
      const data = await graphApi.neighborhood(nodeId, depth);
      setGraphData(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [setGraphData, setLoading, setError]);

  return { loadNeighborhood };
}
