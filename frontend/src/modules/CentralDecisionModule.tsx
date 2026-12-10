import React, { useState } from 'react';
import { LocalizedView, translateCurrent } from '../context/LanguageContext';
import { Sparkles, CheckCircle2, AlertTriangle, TrendingUp, Droplets, IndianRupee, Users } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { apiRequest } from '../services/api';
import { FieldItem } from '../types';
import { ProvenanceBadge } from '../components/ProvenanceBadge';

export const CentralDecisionModule: React.FC<{ fields: FieldItem[] }> = ({ fields }) => {
  const [prompt, setPrompt] = useState(
    'I own two acres of land. I have limited water and a budget of ₹40,000. I want to grow something profitable.'
  );
  const [fieldId, setFieldId] = useState<number | ''>(fields[0]?.id || '');
  const [season, setSeason] = useState('kharif');
  const [loading, setLoading] = useState(false);
  const [plan, setPlan] = useState<any>(null);
  const [error, setError] = useState('');

  const runDecisionEngine = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const res = await apiRequest('/api/decision-engine/plan', {
        method: 'POST',
        body: JSON.stringify({ prompt, field_id: fieldId || null, season }),
      });
      setPlan(res);
    } catch (err: any) {
      setError(translateCurrent(err.message || 'Failed to compute plan'));
    } finally {
      setLoading(false);
    }
  };

  return <LocalizedView>{((
    <div className="space-y-6">
      <div className="bg-gradient-to-r from-[#14452F] to-[#1E5B3F] text-white rounded-2xl p-6 shadow-md">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <div className="flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-amber-300" />
            <h2 className="font-display font-bold text-xl">Central AgroMind AI Decision Engine</h2>
          </div>
          <span className="text-[11px] bg-white/15 px-3 py-1 rounded-full font-semibold">
            Unifies Soil · Weather · Water · Yield ML · Mandi · Buyers · Logistics
          </span>
        </div>
        <form onSubmit={runDecisionEngine} className="space-y-3">
          <textarea
            rows={2}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            className="w-full rounded-xl p-3 text-sm text-charcoal bg-white/95 focus:outline-none"
            placeholder="Describe your land size, water condition, budget, and goal..."
          />
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={fieldId}
              onChange={(e) => setFieldId(e.target.value ? Number(e.target.value) : '')}
              className="px-3 py-2 rounded-xl text-xs font-semibold text-charcoal bg-white"
            >
              <option value="">Auto-select primary field</option>
              {fields.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name} ({f.area_acres} ac · {f.district})
                </option>
              ))}
            </select>
            <select
              value={season}
              onChange={(e) => setSeason(e.target.value)}
              className="px-3 py-2 rounded-xl text-xs font-semibold text-charcoal bg-white"
            >
              <option value="kharif">Kharif Season</option>
              <option value="rabi">Rabi Season</option>
              <option value="zaid">Zaid (Summer)</option>
            </select>
            <button
              type="submit"
              disabled={loading}
              className="px-5 py-2 rounded-xl bg-gold text-charcoal font-bold text-xs hover:bg-amber-400 transition"
            >
              {loading ? 'Analyzing All Modules...' : 'Generate Complete Farming Plan'}
            </button>
          </div>
        </form>
      </div>

      {error && <div className="p-3 rounded-xl bg-red-50 text-red-700 text-xs">{error}</div>}

      {plan && (
        <div className="space-y-5">
          <div className="bg-white rounded-2xl border border-warm-border p-6 shadow-sm space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="text-xs font-bold uppercase text-leaf tracking-wider">Primary Recommended Crop</div>
                <h3 className="font-display text-3xl font-extrabold text-forest">{plan.recommended_crop}</h3>
                <p className="text-xs text-gray-500 mt-0.5">
                  Soil: {plan.soil_context_source} · Weather: {plan.weather_source}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <ProvenanceBadge type={plan.data_source_type} />
                <span className="px-3 py-1 rounded-full bg-emerald-100 text-forest font-bold text-xs">
                  Fit Score: {plan.primary_plan.overall_score}/100
                </span>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="p-3.5 rounded-xl bg-warm border border-warm-border">
                <div className="text-[11px] text-gray-500 flex items-center gap-1"><IndianRupee className="w-3.5 h-3.5" /> Est. Expenses</div>
                <div className="font-display font-bold text-lg text-charcoal">₹{plan.primary_plan.estimated_expenses_inr.toLocaleString('en-IN')}</div>
              </div>
              <div className="p-3.5 rounded-xl bg-warm border border-warm-border">
                <div className="text-[11px] text-gray-500 flex items-center gap-1"><TrendingUp className="w-3.5 h-3.5" /> Est. Yield</div>
                <div className="font-display font-bold text-lg text-charcoal">{plan.primary_plan.estimated_yield_quintals} qtl</div>
              </div>
              <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200">
                <div className="text-[11px] text-emerald-700 flex items-center gap-1"><CheckCircle2 className="w-3.5 h-3.5" /> Est. Net Profit</div>
                <div className="font-display font-bold text-lg text-forest">₹{plan.primary_plan.estimated_profit_inr.toLocaleString('en-IN')}</div>
              </div>
              <div className="p-3.5 rounded-xl bg-warm border border-warm-border">
                <div className="text-[11px] text-gray-500 flex items-center gap-1"><Droplets className="w-3.5 h-3.5" /> Water Need</div>
                <div className="font-display font-bold text-lg text-charcoal">{plan.primary_plan.water_requirement_mm} mm</div>
              </div>
            </div>

            <div className="grid lg:grid-cols-2 gap-6">
              <div>
                <h4 className="font-display font-bold text-sm mb-2">Explainable AI Decision Factors</h4>
                <div className="h-48">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={plan.primary_plan.explainable_factors} layout="vertical" margin={{ left: 20 }}>
                      <XAxis type="number" domain={[0, 100]} hide />
                      <YAxis type="category" dataKey="factor" width={130} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="impact_pct" fill="#14452F" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <ul className="space-y-1 text-xs text-gray-600 mt-2">
                  {plan.primary_plan.explainable_factors.map((f: any) => (
                    <li key={f.factor}>• <strong>{f.factor}:</strong> {f.detail}</li>
                  ))}
                </ul>
              </div>

              <div className="space-y-3 text-xs">
                <div className="p-3.5 rounded-xl bg-warm border border-warm-border">
                  <div className="font-bold text-charcoal mb-1">Harvesting &amp; Market Outlook</div>
                  <p className="text-gray-600">Harvest Window: {plan.primary_plan.harvesting_period}</p>
                  <p className="text-gray-600">Demand Outlook: <strong>{plan.primary_plan.market_demand_outlook}</strong></p>
                  <p className="text-gray-600">Target Mandis: {plan.primary_plan.potential_selling_markets.join(', ')}</p>
                  <p className="text-gray-600">Est. Transport Cost: ₹{plan.primary_plan.estimated_transport_cost_inr.toLocaleString('en-IN')}</p>
                </div>

                <div className="p-3.5 rounded-xl bg-warm border border-warm-border">
                  <div className="font-bold text-charcoal mb-1 flex items-center gap-1.5">
                    <Users className="w-3.5 h-3.5 text-forest" /> Registered Interested Buyers
                  </div>
                  {plan.primary_plan.registered_interested_buyers.length ? (
                    <ul className="space-y-1 text-gray-700">
                      {plan.primary_plan.registered_interested_buyers.map((b: any) => (
                        <li key={b.company_name}>• {b.company_name} ({b.category})</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-gray-500">Regional mandi &amp; open marketplace buyers available at harvest.</p>
                  )}
                </div>

                <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200">
                  <div className="font-bold text-amber-900 mb-1 flex items-center gap-1.5">
                    <AlertTriangle className="w-3.5 h-3.5" /> Risk Factors &amp; Transparency
                  </div>
                  <ul className="space-y-1 text-amber-900/90">
                    {plan.primary_plan.risk_factors.map((r: string) => (
                      <li key={r}>• {r}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>

            <p className="text-[11px] text-gray-500 border-t border-warm-border pt-3">{plan.disclaimer}</p>
          </div>

          {/* Alternative Plans Comparison */}
          <div className="grid md:grid-cols-3 gap-4">
            {plan.alternative_crops.map((alt: any) => (
              <div key={alt.crop} className="bg-white rounded-2xl border border-warm-border p-4 shadow-sm">
                <div className="flex justify-between items-center mb-2">
                  <span className="font-display font-bold text-base text-forest">{alt.crop}</span>
                  <span className="text-xs font-bold bg-warm px-2 py-0.5 rounded-full">Score {alt.overall_score}</span>
                </div>
                <div className="text-xs text-gray-600 space-y-1">
                  <div>Est. Cost: ₹{alt.estimated_expenses_inr.toLocaleString('en-IN')}</div>
                  <div>Est. Yield: {alt.estimated_yield_quintals} qtl</div>
                  <div>Water: {alt.water_requirement_mm} mm</div>
                  <div className="font-bold text-emerald-800">Est. Profit: ₹{alt.estimated_profit_inr.toLocaleString('en-IN')}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  ))}</LocalizedView>;
};
