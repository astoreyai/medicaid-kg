import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';

const TYPE_COLORS: Record<string, string> = {
  Oncology: '#B41E1E',
  'Primary Care': '#003366',
  'Behavioral Health': '#6A5ACD',
  Other: '#64748b',
};

function ProviderNode({ data }: NodeProps) {
  const color = TYPE_COLORS[String(data.provider_type || '')] || '#64748b';
  const spending = Number(data.total_paid || 0);
  const size = Math.max(60, Math.min(160, 40 + Math.log10(spending + 1) * 15));
  const entityClass = String(data.entity_class || '');
  const isOrg = entityClass === 'Organization';

  return (
    <div
      className="rounded-lg border-2 px-2 py-1 shadow-lg text-center"
      style={{
        borderColor: color,
        backgroundColor: `${color}22`,
        minWidth: size,
        maxWidth: 180,
      }}
    >
      <Handle type="target" position={Position.Top} className="!bg-slate-500" />
      <div className="flex items-center justify-center gap-1">
        <span className={`text-[8px] px-1 rounded ${isOrg ? 'bg-amber-600/30 text-amber-400' : 'bg-sky-600/30 text-sky-400'}`}>
          {isOrg ? 'ORG' : 'IND'}
        </span>
      </div>
      <div className="text-[10px] font-semibold text-white truncate" title={String(data.label || '')}>
        {String(data.label || '')}
      </div>
      <div className="text-[9px] text-slate-400">{String(data.provider_type || '')}</div>
      {spending > 0 && (
        <div className="text-[9px] text-green-400">
          ${(spending / 1e6).toFixed(1)}M
        </div>
      )}
      <Handle type="source" position={Position.Bottom} className="!bg-slate-500" />
    </div>
  );
}

export default memo(ProviderNode);
