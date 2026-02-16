import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';

const CLASS_COLORS: Record<string, string> = {
  immunotherapy: '#FF6347',
  targeted: '#20B2AA',
  chemotherapy: '#4169E1',
  hormonal: '#DDA0DD',
  supportive: '#90EE90',
  biosimilar: '#87CEEB',
};

function DrugClassNode({ data }: NodeProps) {
  const label = String(data.label || '');
  const color = CLASS_COLORS[label.toLowerCase()] || '#FF6347';

  return (
    <div
      className="border-2 shadow-lg flex items-center justify-center px-4 py-1"
      style={{
        borderColor: color,
        backgroundColor: `${color}22`,
        borderRadius: 999,
        minWidth: 80,
      }}
    >
      <Handle type="target" position={Position.Top} className="!bg-slate-500" />
      <div className="text-[10px] font-semibold text-white">{label}</div>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-500" />
    </div>
  );
}

export default memo(DrugClassNode);
