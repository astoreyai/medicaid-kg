import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';

function MetroNode({ data }: NodeProps) {
  return (
    <div
      className="rounded-lg border-2 px-2 py-1 shadow-lg text-center"
      style={{
        borderColor: '#2C3E50',
        backgroundColor: '#2C3E5022',
        minWidth: 80,
      }}
    >
      <Handle type="target" position={Position.Top} className="!bg-slate-500" />
      <div className="text-[10px] font-semibold text-white truncate">
        {String(data.label || '')}
      </div>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-500" />
    </div>
  );
}

export default memo(MetroNode);
