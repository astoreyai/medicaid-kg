import { useAgentStore } from '../../stores/agentStore';

const PERSONA_ICONS: Record<string, string> = {
  medical_informaticist: 'MI',
  health_economist: 'HE',
  biostatistician: 'BS',
  clinician_advisor: 'CA',
};

const PERSONA_COLORS: Record<string, string> = {
  medical_informaticist: '#3B82F6',
  health_economist: '#10B981',
  biostatistician: '#8B5CF6',
  clinician_advisor: '#F59E0B',
};

export default function PersonaSelector() {
  const { persona, setPersona, personas } = useAgentStore();

  return (
    <div className="flex gap-1 px-3 py-2 border-b border-slate-700">
      {Object.entries(personas).map(([key, p]: [string, any]) => (
        <button
          key={key}
          onClick={() => setPersona(key)}
          title={`${p.label}: ${p.description}`}
          className={`flex items-center gap-1 px-2 py-0.5 rounded text-[10px] transition-colors ${
            persona === key
              ? 'text-white'
              : 'text-slate-500 hover:text-slate-300'
          }`}
          style={{
            backgroundColor:
              persona === key ? `${PERSONA_COLORS[key]}33` : 'transparent',
            borderColor: persona === key ? PERSONA_COLORS[key] : 'transparent',
            borderWidth: 1,
            borderStyle: 'solid',
          }}
        >
          <span
            className="font-bold"
            style={{ color: PERSONA_COLORS[key] || '#64748b' }}
          >
            {PERSONA_ICONS[key] || '??'}
          </span>
          <span className="hidden lg:inline">{p.label}</span>
        </button>
      ))}

      {Object.keys(personas).length === 0 && (
        <div className="text-[10px] text-slate-600">Loading personas...</div>
      )}
    </div>
  );
}
