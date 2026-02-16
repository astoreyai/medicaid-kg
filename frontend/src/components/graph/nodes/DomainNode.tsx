import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';

function DomainNode({ data }: NodeProps) {
  return (
    <div
      className="border-2 shadow-lg flex items-center justify-center"
      style={{
        borderColor: '#9B59B6',
        backgroundColor: '#9B59B622',
        width: 90,
        height: 60,
        transform: 'rotate(45deg)',
      }}
    >
      <Handle type="target" position={Position.Top} className="!bg-slate-500" />
      <div style={{ transform: 'rotate(-45deg)' }} className="text-center">
        <div className="text-[10px] font-semibold text-white">
          {String(data.label || '').replace(/_/g, ' ')}
        </div>
      </div>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-500" />
    </div>
  );
}

export default memo(DomainNode);
