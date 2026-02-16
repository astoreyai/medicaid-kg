import { useState, useEffect, useCallback } from 'react';
import { drilldownApi } from '../../api/client';
import { useDrilldownStore } from '../../stores/drilldownStore';

interface TreeNode {
  prefix: string;
  code_count: number;
  total_paid: number;
  total_claims: number;
  provider_count: number;
}

function formatSpending(val: number): string {
  if (val >= 1e9) return `$${(val / 1e9).toFixed(1)}B`;
  if (val >= 1e6) return `$${(val / 1e6).toFixed(0)}M`;
  if (val >= 1e3) return `$${(val / 1e3).toFixed(0)}K`;
  return `$${val.toFixed(0)}`;
}

export default function HcpcsTreeBrowser() {
  const [path, setPath] = useState<string[]>([]);
  const [nodes, setNodes] = useState<TreeNode[]>([]);
  const [loading, setLoading] = useState(true);
  const openHcpcs = useDrilldownStore((s) => s.openHcpcs);

  const currentPrefix = path.join('');

  const loadLevel = useCallback(async (prefix: string) => {
    setLoading(true);
    try {
      const data = await drilldownApi.hcpcsTree(prefix);
      setNodes(data);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadLevel(currentPrefix);
  }, [currentPrefix, loadLevel]);

  const navigate = (prefix: string) => {
    if (prefix.length <= 5) {
      setPath(prefix.split('').filter(Boolean));
    }
  };

  const goBack = () => {
    setPath((prev) => prev.slice(0, -1));
  };

  const totalSpending = nodes.reduce((s, n) => s + n.total_paid, 0);

  return (
    <div className="flex flex-col h-full">
      {/* Breadcrumb */}
      <div className="flex items-center gap-1 px-3 py-2 border-b border-slate-800">
        <button
          onClick={() => setPath([])}
          className={`text-[10px] px-1.5 py-0.5 rounded ${
            path.length === 0 ? 'text-cyan-400 bg-cyan-900/20' : 'text-slate-400 hover:text-white'
          }`}
        >
          All
        </button>
        {path.map((segment, i) => (
          <span key={i} className="flex items-center gap-1">
            <span className="text-slate-600 text-[10px]">/</span>
            <button
              onClick={() => setPath(path.slice(0, i + 1))}
              className={`text-[10px] px-1.5 py-0.5 rounded ${
                i === path.length - 1 ? 'text-cyan-400 bg-cyan-900/20' : 'text-slate-400 hover:text-white'
              }`}
            >
              {path.slice(0, i + 1).join('')}
            </button>
          </span>
        ))}
        {path.length > 0 && (
          <button onClick={goBack} className="text-slate-500 hover:text-white text-xs ml-auto">
            &larr;
          </button>
        )}
      </div>

      {/* Summary */}
      <div className="px-3 py-1 text-[9px] text-slate-600 border-b border-slate-800">
        {nodes.length} groups | {formatSpending(totalSpending)} total
      </div>

      {/* Tree nodes */}
      <div className="flex-1 overflow-y-auto">
        {loading ? (
          <div className="text-xs text-slate-400 p-3 animate-pulse">Loading...</div>
        ) : nodes.length === 0 ? (
          <div className="text-xs text-slate-500 p-3">No codes found</div>
        ) : (
          nodes.map((node) => {
            const isLeaf = node.code_count === 1;
            const pct = totalSpending > 0 ? (node.total_paid / totalSpending) * 100 : 0;

            return (
              <div
                key={node.prefix}
                className="flex items-center px-3 py-1.5 hover:bg-slate-800/50 cursor-pointer border-b border-slate-800/50 group"
                onClick={() => {
                  if (isLeaf) {
                    openHcpcs(node.prefix, node.prefix);
                  } else {
                    navigate(node.prefix);
                  }
                }}
              >
                {/* Prefix badge */}
                <span className="text-xs font-mono text-orange-400 w-14 shrink-0">
                  {node.prefix}
                </span>

                {/* Spending bar */}
                <div className="flex-1 mx-2">
                  <div className="flex items-center gap-2">
                    <div className="flex-1 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-cyan-600 to-cyan-400 rounded-full"
                        style={{ width: `${Math.min(pct, 100)}%` }}
                      />
                    </div>
                    <span className="text-[9px] text-slate-500 w-8 text-right">
                      {pct >= 1 ? `${pct.toFixed(0)}%` : '<1%'}
                    </span>
                  </div>
                  <div className="flex justify-between mt-0.5">
                    <span className="text-[9px] text-slate-500">
                      {node.code_count} code{node.code_count !== 1 ? 's' : ''} | {node.provider_count.toLocaleString()} providers
                    </span>
                    <span className="text-[9px] text-green-400">
                      {formatSpending(node.total_paid)}
                    </span>
                  </div>
                </div>

                {/* Arrow for non-leaf */}
                {!isLeaf && (
                  <span className="text-slate-600 group-hover:text-slate-300 text-xs ml-1">
                    &rsaquo;
                  </span>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
