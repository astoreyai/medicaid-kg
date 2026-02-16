import { useState, useMemo } from 'react';

interface TimeSliderProps {
  data: Array<{
    month: string;
    total_paid: number;
    total_claims: number;
    provider_count: number;
  }>;
}

export default function TimeSlider({ data }: TimeSliderProps) {
  const [index, setIndex] = useState(data.length - 1);

  const current = data[index];
  const maxSpending = useMemo(
    () => Math.max(...data.map((d) => d.total_paid)),
    [data],
  );

  return (
    <div className="bg-slate-900 border-t border-slate-700 px-4 py-2">
      <div className="flex items-center gap-4">
        {/* Sparkline */}
        <div className="flex-1 flex items-end gap-px h-8">
          {data.map((d, i) => (
            <div
              key={d.month}
              className={`flex-1 rounded-t cursor-pointer transition-colors ${
                i === index ? 'bg-blue-500' : 'bg-slate-700 hover:bg-slate-600'
              }`}
              style={{ height: `${(d.total_paid / maxSpending) * 100}%`, minHeight: 2 }}
              onClick={() => setIndex(i)}
              title={`${d.month}: $${(d.total_paid / 1e9).toFixed(2)}B`}
            />
          ))}
        </div>

        {/* Current stats */}
        {current && (
          <div className="text-right min-w-[120px]">
            <div className="text-xs font-mono text-white">{current.month}</div>
            <div className="text-[10px] text-green-400">
              ${(current.total_paid / 1e9).toFixed(2)}B
            </div>
            <div className="text-[10px] text-slate-400">
              {current.total_claims?.toLocaleString()} claims
            </div>
          </div>
        )}
      </div>

      {/* Slider */}
      <input
        type="range"
        min={0}
        max={data.length - 1}
        value={index}
        onChange={(e) => setIndex(Number(e.target.value))}
        className="w-full mt-1"
      />
    </div>
  );
}
