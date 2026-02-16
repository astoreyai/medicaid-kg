import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';

const TYPOLOGY_COLORS: Record<string, string> = {
  'Type 1: Integrated': '#2E8B57',
  'Type 2: Imaging-Focused': '#4682B4',
  'Type 3: Fragmented': '#DAA520',
  'Type 4: PCM-Dominant': '#CD853F',
  'Type 5: Absent/Minimal': '#B41E1E',
};

function StateNode({ data }: NodeProps) {
  const color = TYPOLOGY_COLORS[String(data.model_type || '')] || '#64748b';
  const providers = Number(data.provider_count || 0);

  return (
    <div
      className="border-2 shadow-lg flex flex-col items-center justify-center"
      style={{
        borderColor: color,
        backgroundColor: `${color}22`,
        width: 70,
        height: 70,
      }}
    >
      <Handle type="target" position={Position.Top} className="!bg-slate-500" />
      <div className="text-sm font-bold text-white">{String(data.label || '')}</div>
      <div className="text-[8px] text-slate-400">{providers.toLocaleString()} providers</div>
      <div
        className="text-[7px] px-1 rounded mt-0.5"
        style={{ backgroundColor: `${color}44`, color }}
      >
        {String(data.model_type || '').replace(/Type \d: /, '')}
      </div>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-500" />
    </div>
  );
}

export default memo(StateNode);
