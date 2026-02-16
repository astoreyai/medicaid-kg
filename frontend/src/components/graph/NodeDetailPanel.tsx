import { useEffect } from 'react';
import { useGraphStore } from '../../stores/graphStore';
import { useDrilldownStore } from '../../stores/drilldownStore';

/**
 * Bridge: when a node is selected in the graph, open it in the unified DetailPanel.
 * This component no longer renders its own panel.
 */
export default function NodeDetailPanel() {
  const { selectedNode, nodes, selectNode } = useGraphStore();
  const { openProvider, openState, openHcpcs } = useDrilldownStore();

  useEffect(() => {
    if (!selectedNode) return;
    const nodeData = nodes.find((n) => n.id === selectedNode)?.data;
    if (!nodeData) return;

    const et = nodeData.entityType;
    if (et === 'provider' && nodeData.npi) {
      openProvider(String(nodeData.npi), String(nodeData.label || nodeData.npi));
    } else if (et === 'state') {
      openState(String(nodeData.state || nodeData.label));
    } else if (et === 'hcpcs' && nodeData.code) {
      openHcpcs(String(nodeData.code), String(nodeData.label || nodeData.code));
    }
    // Clear graph selection after forwarding to drilldown
    selectNode(null);
  }, [selectedNode, nodes, openProvider, openState, openHcpcs, selectNode]);

  // This component no longer renders anything visible.
  // The DetailPanel in App.tsx handles all display.
  return null;
}
