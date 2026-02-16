import { useMapStore } from '../../stores/mapStore';

const METRIC_GROUPS = [
  {
    group: 'Overview',
    metrics: [
      { id: 'spending', label: 'Total Spending', field: 'total_paid' },
      { id: 'claims', label: 'Claims Volume', field: 'total_claims' },
      { id: 'beneficiaries', label: 'Beneficiaries', field: 'total_beneficiaries' },
      { id: 'providers', label: 'Provider Count', field: 'provider_count' },
    ],
  },
  {
    group: 'Clinical Services',
    metrics: [
      { id: 'em_visits', label: 'E&M / Office Visits', field: 'em_visits_spending' },
      { id: 'ed_visits', label: 'Emergency Dept', field: 'ed_visits_spending' },
      { id: 'hospital_outpatient', label: 'Hospital Outpatient', field: 'hospital_outpatient_spending' },
      { id: 'behavioral_health', label: 'Behavioral Health', field: 'behavioral_health_spending' },
      { id: 'psychotherapy', label: 'Psychotherapy', field: 'psychotherapy_spending' },
    ],
  },
  {
    group: 'Home & Community',
    metrics: [
      { id: 'home_health', label: 'Home Health / Personal Care', field: 'home_health_spending' },
      { id: 'habilitation', label: 'Habilitation', field: 'habilitation_spending' },
      { id: 'case_management', label: 'Case Management', field: 'case_management_spending' },
      { id: 'transportation', label: 'Transportation', field: 'transportation_spending' },
      { id: 'nursing', label: 'Nursing Services', field: 'nursing_spending' },
    ],
  },
  {
    group: 'Therapy & Rehab',
    metrics: [
      { id: 'rehabilitation', label: 'Rehabilitation', field: 'rehabilitation_spending' },
      { id: 'speech_language', label: 'Speech & Language', field: 'speech_language_spending' },
      { id: 'aba_therapy', label: 'ABA Therapy', field: 'aba_therapy_spending' },
    ],
  },
  {
    group: 'Diagnostics',
    metrics: [
      { id: 'imaging', label: 'Imaging / Radiology', field: 'imaging_spending' },
      { id: 'lab_pathology', label: 'Lab & Pathology', field: 'lab_pathology_spending' },
    ],
  },
  {
    group: 'Pharmacy & Treatment',
    metrics: [
      { id: 'pharmacy_all', label: 'All Drugs (J-codes)', field: 'pharmacy_all_spending' },
      { id: 'j9_drugs', label: 'J9 Antineoplastic', field: 'j9_drugs_spending' },
      { id: 'dialysis', label: 'Dialysis', field: 'dialysis_spending' },
      { id: 'dme', label: 'DME & Supplies', field: 'dme_spending' },
    ],
  },
  {
    group: 'Dental & Vision',
    metrics: [
      { id: 'dental', label: 'Dental', field: 'dental_spending' },
      { id: 'vision', label: 'Vision Services', field: 'vision_spending' },
    ],
  },
  {
    group: 'Vaccines & COVID',
    metrics: [
      { id: 'vaccines', label: 'Vaccines', field: 'vaccines_spending' },
      { id: 'covid', label: 'COVID-19', field: 'covid_spending' },
    ],
  },
  {
    group: 'Surgery & Anesthesia',
    metrics: [
      { id: 'surgery_all', label: 'All Surgery', field: 'surgery_all_spending' },
      { id: 'surgery_musculoskeletal', label: 'Musculoskeletal Surgery', field: 'surgery_musculoskeletal_spending' },
      { id: 'surgery_digestive', label: 'Digestive Surgery', field: 'surgery_digestive_spending' },
      { id: 'anesthesia', label: 'Anesthesia', field: 'anesthesia_spending' },
    ],
  },
  {
    group: 'Other Categories',
    metrics: [
      { id: 't_codes_all', label: 'T-Codes (State Plans)', field: 't_codes_all_spending' },
      { id: 's_codes_all', label: 'S-Codes (Private Payers)', field: 's_codes_all_spending' },
      { id: 'medical_supplies', label: 'Medical Supplies', field: 'medical_supplies_spending' },
      { id: 'enteral_parenteral', label: 'Enteral/Parenteral Nutrition', field: 'enteral_parenteral_spending' },
      { id: 'orthotics', label: 'Orthotics/Prosthetics', field: 'orthotics_spending' },
      { id: 'cms_procedures', label: 'CMS Procedures', field: 'cms_procedures_spending' },
      { id: 'temp_codes', label: 'Temporary Codes', field: 'temp_codes_spending' },
    ],
  },
  {
    group: 'Survivorship',
    metrics: [
      { id: 'survivorship', label: 'Survivorship Care', field: 'survivorship_spending' },
    ],
  },
];

const LAYERS = [
  { id: 'choropleth' as const, label: 'States' },
  { id: 'scatter' as const, label: 'Providers' },
  { id: 'arcs' as const, label: 'Billing Flows' },
  { id: 'hexbin' as const, label: 'Density' },
];

export default function MapControls() {
  const { layers, toggleLayer, metric, setMetric, selectedState, setSelectedState } = useMapStore();

  return (
    <div className="flex items-center gap-4 px-4 py-2 bg-slate-900 border-b border-slate-700">
      {/* Metric selector - grouped */}
      <div className="flex items-center gap-2">
        <span className="text-[10px] text-slate-500 uppercase">Metric</span>
        <select
          value={metric}
          onChange={(e) => setMetric(e.target.value)}
          className="bg-slate-800 border border-slate-700 rounded px-2 py-0.5 text-xs text-white max-w-[220px]"
        >
          {METRIC_GROUPS.map((g) => (
            <optgroup key={g.group} label={g.group}>
              {g.metrics.map((m) => (
                <option key={m.id} value={m.id}>{m.label}</option>
              ))}
            </optgroup>
          ))}
        </select>
      </div>

      {/* Layer toggles */}
      <div className="flex items-center gap-1">
        <span className="text-[10px] text-slate-500 uppercase mr-1">Layers</span>
        {LAYERS.map((l) => (
          <button
            key={l.id}
            onClick={() => toggleLayer(l.id)}
            className={`px-2 py-0.5 text-[10px] rounded border transition-colors ${
              layers[l.id]
                ? 'border-blue-500 bg-blue-900/30 text-blue-400'
                : 'border-slate-700 text-slate-500 hover:text-slate-300'
            }`}
          >
            {l.label}
          </button>
        ))}
      </div>

      {/* Selected state indicator */}
      {selectedState && (
        <div className="flex items-center gap-1 ml-auto">
          <span className="text-xs text-blue-400">{selectedState}</span>
          <button
            onClick={() => setSelectedState(null)}
            className="text-slate-500 hover:text-white text-xs"
          >
            &times;
          </button>
        </div>
      )}
    </div>
  );
}

// Export for use by MapView
export function getMetricField(metricId: string): string {
  for (const g of METRIC_GROUPS) {
    for (const m of g.metrics) {
      if (m.id === metricId) return m.field;
    }
  }
  return 'total_paid';
}

export function getMetricLabel(metricId: string): string {
  for (const g of METRIC_GROUPS) {
    for (const m of g.metrics) {
      if (m.id === metricId) return m.label;
    }
  }
  return 'Total Spending';
}
