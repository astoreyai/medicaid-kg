import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';

function HcpcsNode({ data }: NodeProps) {
  const isJ9 = data.is_j9;
  const color = isJ9 ? '#FF6347' : '#FF8C00';
  const spending = Number(data.total_paid || 0);

  return (
    <div
      className="px-3 py-1 border-2 shadow-lg text-center"
      style={{
        borderColor: color,
        backgroundColor: `${color}22`,
        clipPath: 'polygon(25% 0%, 75% 0%, 100% 50%, 75% 100%, 25% 100%, 0% 50%)',
        minWidth: 80,
        minHeight: 50,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <Handle type="target" position={Position.Top} className="!bg-slate-500" />
      <div className="text-[10px] font-bold text-white">{String(data.label || '')}</div>
      <div className="text-[8px] text-slate-400">{String(data.code || '')}</div>
      {spending > 0 && (
        <div className="text-[8px] text-green-400">
          ${spending >= 1e9 ? `${(spending / 1e9).toFixed(1)}B` : `${(spending / 1e6).toFixed(1)}M`}
        </div>
      )}
      <Handle type="source" position={Position.Bottom} className="!bg-slate-500" />
    </div>
  );
}

export default memo(HcpcsNode);
