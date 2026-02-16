import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';

function CancerTypeNode({ data }: NodeProps) {
  return (
    <div
      className="border-2 shadow-lg rounded-full flex items-center justify-center"
      style={{
        borderColor: '#E74C3C',
        backgroundColor: '#E74C3C22',
        width: 70,
        height: 70,
      }}
    >
      <Handle type="target" position={Position.Top} className="!bg-slate-500" />
      <div className="text-[10px] font-semibold text-white text-center px-1">
        {String(data.label || '')}
      </div>
      <Handle type="source" position={Position.Bottom} className="!bg-slate-500" />
    </div>
  );
}

export default memo(CancerTypeNode);
