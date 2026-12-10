import React, { useEffect, useState } from 'react';
import {
  TrendingUp, ShoppingBag, Truck, Bot, Mic, Volume2, Trash2,
  ShieldCheck, QrCode, Users, Gavel, Bell, Snowflake, BookOpen, MessageSquare
} from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from 'recharts';
import { apiRequest } from '../services/api';
import { ProvenanceBadge } from '../components/ProvenanceBadge';
import { LanguageSelect } from '../components/LanguageSelect';
import { LocalizedView, translateCurrent, useLanguage } from '../context/LanguageContext';

export const MarketLogisticsAssistantModules: React.FC<{ activeSubTab: string; userRole: string }> = ({
  activeSubTab,
  userRole,
}) => {
  const { language: lang } = useLanguage();
  // --- Market Intelligence ---
  const [cropFilter, setCropFilter] = useState('Rice');
  const [marketData, setMarketData] = useState<any>(null);
  const [compareData, setCompareData] = useState<any>(null);
  const [forecastData, setForecastData] = useState<any>(null);
  const [alertPrice, setAlertPrice] = useState(2600);
  const [alertMsg, setAlertMsg] = useState('');

  const loadMarket = async () => {
    const [prices, cmp, fc] = await Promise.all([
      apiRequest(`/api/market/prices?crop=${encodeURIComponent(cropFilter)}&limit=40`),
      apiRequest(`/api/market/compare?crop=${encodeURIComponent(cropFilter)}`),
      apiRequest(`/api/market/forecast?crop=${encodeURIComponent(cropFilter)}&horizon_days=7`),
    ]);
    setMarketData(prices);
    setCompareData(cmp);
    setForecastData(fc);
  };

  const registerAlert = async () => {
    const res = await apiRequest('/api/market/alerts', {
      method: 'POST',
      body: JSON.stringify({ crop_name: cropFilter, market_name: 'Primary APMC', target_modal_price_quintal: alertPrice }),
    });
    setAlertMsg(res.immediately_triggered ? 'Price alert triggered immediately!' : 'Price alert registered.');
  };

  // --- Marketplace, Matching, Reverse Auctions, Group Sell, Orders ---
  const [listings, setListings] = useState<any[]>([]);
  const [matches, setMatches] = useState<any>(null);
  const [auctions, setAuctions] = useState<any[]>([]);
  const [groupPools, setGroupPools] = useState<any[]>([]);
  const [negotiations, setNegotiations] = useState<any[]>([]);
  const [orders, setOrders] = useState<any[]>([]);
  const [newList, setNewList] = useState({ crop_name: 'Groundnut', quantity_kg: 800, expected_price_per_kg: 68, minimum_price_per_kg: 62, location_district: 'Mandya', location_state: 'Karnataka', enable_reverse_auction: true });
  const [newPool, setNewPool] = useState({ crop_name: 'Onion', target_quantity_kg: 900, initial_contribution_kg: 300, target_price_per_kg: 27, district: 'Mandya', state: 'Karnataka' });
  const [traceData, setTraceData] = useState<any>(null);

  const loadMarketplace = async () => {
    const [ls, aucs, pools, negs, ords] = await Promise.all([
      apiRequest('/api/marketplace/listings'),
      apiRequest('/api/marketplace/auctions'),
      apiRequest('/api/marketplace/group-sell'),
      apiRequest('/api/marketplace/negotiations'),
      apiRequest('/api/marketplace/orders'),
    ]);
    setListings(Array.isArray(ls) ? ls : ls.items || []);
    setAuctions(Array.isArray(aucs) ? aucs : aucs.items || []);
    setGroupPools(Array.isArray(pools) ? pools : pools.items || []);
    setNegotiations(Array.isArray(negs) ? negs : negs.items || []);
    setOrders(Array.isArray(ords) ? ords : ords.items || []);
  };

  const publishListing = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/api/marketplace/listings', { method: 'POST', body: JSON.stringify(newList) });
    loadMarketplace();
  };

  const findMatches = async (listingId: number) => {
    const res = await apiRequest(`/api/marketplace/match/${listingId}`);
    setMatches(res);
  };

  const awardAuction = async (auctionId: number, bidId: number) => {
    await apiRequest(`/api/marketplace/auctions/${auctionId}/award/${bidId}`, { method: 'POST' });
    loadMarketplace();
  };

  const acceptNegotiation = async (negId: number) => {
    await apiRequest(`/api/marketplace/negotiations/${negId}/accept`, { method: 'POST' });
    loadMarketplace();
  };

  const joinPool = async (poolId: number) => {
    await apiRequest(`/api/marketplace/group-sell/${poolId}/join`, {
      method: 'POST',
      body: JSON.stringify({ quantity_kg: 300, consent_confirmed: true }),
    });
    loadMarketplace();
  };

  const createPool = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/api/marketplace/group-sell', { method: 'POST', body: JSON.stringify(newPool) });
    loadMarketplace();
  };

  const viewTrace = async (code: string) => {
    const res = await apiRequest(`/api/traceability/${code}`);
    setTraceData(res);
  };

  // --- Logistics & Cold Storage ---
  const [quotes, setQuotes] = useState<any[]>([]);
  const [transBookings, setTransBookings] = useState<any[]>([]);
  const [coldStorages, setColdStorages] = useState<any[]>([]);
  const [cargoKg, setCargoKg] = useState(900);
  const [distKm, setDistKm] = useState(55);

  const loadLogistics = async () => {
    const [q, tb, cs] = await Promise.all([
      apiRequest(`/api/logistics/optimize?cargo_weight_kg=${cargoKg}&distance_km=${distKm}`),
      apiRequest('/api/logistics/bookings'),
      apiRequest('/api/cold-storage/nearby'),
    ]);
    setQuotes(q.recommended_options || []);
    setTransBookings(Array.isArray(tb) ? tb : tb.items || []);
    setColdStorages(Array.isArray(cs) ? cs : cs.items || []);
  };

  const bookVehicle = async (vehicleId: number) => {
    await apiRequest('/api/logistics/bookings', {
      method: 'POST',
      body: JSON.stringify({ vehicle_id: vehicleId, pickup_location: 'Mandya Farm Gate', dropoff_location: 'Bengaluru Yeshwanthpur APMC', distance_km: distKm, cargo_weight_kg: cargoKg }),
    });
    loadLogistics();
  };

  const bookColdStorage = async (storageId: number) => {
    await apiRequest('/api/cold-storage/book', {
      method: 'POST',
      body: JSON.stringify({ storage_id: storageId, crop_name: 'Onion', quantity_tons: 1.5, days: 15 }),
    });
    loadLogistics();
  };

  // --- Multilingual Assistant, Memory, Schemes, Experts, Community, Inputs ---
  const [chatMsg, setChatMsg] = useState('');
  const [chatLog, setChatLog] = useState<any[]>([]);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [memoryData, setMemoryData] = useState<any>(null);
  const [schemes, setSchemes] = useState<any[]>([]);
  const [experts, setExperts] = useState<any[]>([]);
  const [posts, setPosts] = useState<any[]>([]);
  const [inputs, setInputs] = useState<any[]>([]);
  const [newPost, setNewPost] = useState({ title: '', body: '', crop_tag: 'Groundnut' });

  const loadAssistantEcosystem = async () => {
    const [mem, sch, exp, pst, inp] = await Promise.all([
      apiRequest('/api/assistant/memory'),
      apiRequest('/api/schemes'),
      apiRequest('/api/experts'),
      apiRequest('/api/community/posts'),
      apiRequest('/api/inputs'),
    ]);
    setMemoryData(mem);
    setSchemes(Array.isArray(sch) ? sch : sch.items || []);
    setExperts(Array.isArray(exp) ? exp : exp.items || []);
    setPosts(Array.isArray(pst) ? pst : pst.items || []);
    setInputs(Array.isArray(inp) ? inp : inp.items || []);
  };

  const sendChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatMsg.trim()) return;
    const userText = chatMsg;
    setChatLog((prev) => [...prev, { sender: 'user', text: userText }]);
    setChatMsg('');
    const res = await apiRequest('/api/assistant/chat', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId, message: userText, language: lang, use_personal_memory: true }),
    });
    setSessionId(res.session_id);
    setChatLog((prev) => [...prev, { sender: 'assistant', text: res.reply, citations: res.citations }]);
  };

  const startVoiceInput = () => {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      alert(translateCurrent('Browser SpeechRecognition API not supported on this browser; please type your question.'));
      return;
    }
    const rec = new SR();
    rec.lang = lang === 'hi' ? 'hi-IN' : lang === 'kn' ? 'kn-IN' : lang === 'mr' ? 'mr-IN' : 'en-IN';
    rec.onresult = (ev: any) => setChatMsg(ev.results[0][0].transcript);
    rec.start();
  };

  const speakText = (text: string) => {
    if ('speechSynthesis' in window) {
      const utt = new SpeechSynthesisUtterance(text);
      utt.lang = lang === 'hi' ? 'hi-IN' : lang === 'kn' ? 'kn-IN' : lang === 'mr' ? 'mr-IN' : 'en-IN';
      window.speechSynthesis.speak(utt);
    }
  };

  const deleteMem = async (id: number) => {
    await apiRequest(`/api/assistant/memory/${id}`, { method: 'DELETE' });
    loadAssistantEcosystem();
  };

  const bookExpert = async (expertId: number) => {
    await apiRequest('/api/experts/consultations', {
      method: 'POST',
      body: JSON.stringify({ expert_id: expertId, topic: 'Crop Protection & Soil Nutrient Review', description: 'Need advice on leaf health and pre-harvest scheduling.', scheduled_slot: 'Mon 10:00-12:00' }),
    });
    alert(translateCurrent('Consultation requested!'));
  };

  const submitCommunityPost = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/api/community/posts', { method: 'POST', body: JSON.stringify(newPost) });
    setNewPost({ title: '', body: '', crop_tag: 'Groundnut' });
    loadAssistantEcosystem();
  };

  useEffect(() => {
    if (activeSubTab === 'market') loadMarket();
    if (activeSubTab === 'marketplace') loadMarketplace();
    if (activeSubTab === 'logistics') loadLogistics();
    if (activeSubTab === 'assistant') loadAssistantEcosystem();
  }, [activeSubTab]);

  return <LocalizedView>{((
    <div className="space-y-6">
      {/* MARKET INTELLIGENCE */}
      {activeSubTab === 'market' && (
        <div className="space-y-6">
          <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-4">
            <div className="flex flex-wrap justify-between items-center gap-3">
              <h3 className="font-display font-bold text-lg flex items-center gap-2"><TrendingUp className="w-5 h-5 text-forest" /> AGMARKNET Mandi Intelligence &amp; AI Forecasting</h3>
              <div className="flex items-center gap-2">
                <select value={cropFilter} onChange={(e) => setCropFilter(e.target.value)} className="px-3 py-1.5 rounded-xl border border-warm-border text-xs font-bold bg-warm">
                  {['Rice', 'Wheat', 'Maize', 'Soyabean', 'Arhar', 'Green Gram'].map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
                <button onClick={loadMarket} className="px-4 py-1.5 rounded-xl bg-forest text-white text-xs font-bold">Analyze Market</button>
              </div>
            </div>

            {forecastData && (
              <div className="grid lg:grid-cols-2 gap-6">
                <div className="p-4 rounded-xl border border-warm-border space-y-2">
                  <div className="flex justify-between items-center">
                    <span className="text-xs font-bold">Historical Mandi Modal Prices (₹/Quintal)</span>
                    <ProvenanceBadge type="Historical Data" />
                  </div>
                  <div className="h-52">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={forecastData.historical_series}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                        <YAxis tick={{ fontSize: 10 }} />
                        <Tooltip />
                        <Line type="monotone" dataKey="modal_price_quintal" stroke="#14452F" strokeWidth={2} name="Historical Modal ₹" />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="p-4 rounded-xl border border-indigo-200 bg-indigo-50/40 space-y-2">
                  <div className="flex justify-between items-center">
                    <span className="text-xs font-bold">7-Day AI Forecast (Separated from Actuals)</span>
                    <ProvenanceBadge type={forecastData.ai_forecast.data_source_type} />
                  </div>
                  <div className="text-xs">
                    Demand Outlook: <strong className="text-forest">{forecastData.ai_forecast.demand_indicator}</strong> ({forecastData.ai_forecast.demand_confidence_pct}% confidence)
                  </div>
                  <div className="h-44">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={forecastData.ai_forecast.forecast_series}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="day_ahead" tickFormatter={(v) => `Day +${v}`} tick={{ fontSize: 10 }} />
                        <YAxis tick={{ fontSize: 10 }} />
                        <Tooltip />
                        <Line type="monotone" dataKey="predicted_modal_price_quintal" stroke="#4F46E5" strokeDasharray="4 4" strokeWidth={2} name="Predicted ₹/qtl" />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                  <p className="text-[11px] text-gray-600">{forecastData.ai_forecast.disclaimer}</p>
                </div>
              </div>
            )}

            {compareData && (
              <div className="grid md:grid-cols-2 gap-4 pt-2 border-t border-warm-border text-xs">
                <div className="space-y-2">
                  <div className="font-bold">Best Selling Mandi Comparison ({compareData.crop})</div>
                  {compareData.mandi_comparison.slice(0, 5).map((m: any) => (
                    <div key={`${m.market_name}-${m.price_date}`} className="flex justify-between p-2 rounded-lg bg-warm">
                      <span><strong>{m.market_name}</strong> ({m.state}) · {m.arrival_tonnes}t arrivals</span>
                      <strong className="text-forest">₹{m.modal_price_quintal}/qtl</strong>
                    </div>
                  ))}
                </div>
                <div className="space-y-2 p-4 rounded-xl bg-warm border border-warm-border">
                  <div className="font-bold flex items-center gap-1.5"><Bell className="w-4 h-4 text-gold" /> Set Price Threshold Alert</div>
                  <div className="flex gap-2">
                    <input type="number" value={alertPrice} onChange={(e) => setAlertPrice(Number(e.target.value))} className="flex-1 px-3 py-2 rounded-xl border border-warm-border bg-white" />
                    <button onClick={registerAlert} className="px-4 py-2 rounded-xl bg-forest text-white font-bold">Set Alert</button>
                  </div>
                  {alertMsg && <p className="text-emerald-700 font-semibold">{alertMsg}</p>}
                  {marketData && <div className="text-[11px] text-gray-500">Live data.gov.in API configured: {marketData.live_api_configured ? 'Yes' : 'No (using validated AGMARKNET archive)'}</div>}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* MARKETPLACE, MATCHING, REVERSE AUCTION, GROUP SELL */}
      {activeSubTab === 'marketplace' && (
        <div className="space-y-6">
          <div className="grid lg:grid-cols-12 gap-6">
            {userRole === 'farmer' && (
              <div className="lg:col-span-4 bg-white rounded-2xl border border-warm-border p-5 space-y-3 text-xs">
                <h3 className="font-display font-bold text-base flex items-center gap-2"><ShoppingBag className="w-4 h-4 text-forest" /> Publish Harvest Listing</h3>
                <form onSubmit={publishListing} className="space-y-2.5">
                  <input value={newList.crop_name} onChange={(e) => setNewList({ ...newList, crop_name: e.target.value })} placeholder="Crop Name" className="w-full px-3 py-2 rounded-xl border border-warm-border" />
                  <div className="grid grid-cols-3 gap-2">
                    <input type="number" value={newList.quantity_kg} onChange={(e) => setNewList({ ...newList, quantity_kg: Number(e.target.value) })} placeholder="Qty kg" className="px-2 py-2 rounded-xl border border-warm-border" />
                    <input type="number" value={newList.expected_price_per_kg} onChange={(e) => setNewList({ ...newList, expected_price_per_kg: Number(e.target.value) })} placeholder="Exp ₹/kg" className="px-2 py-2 rounded-xl border border-warm-border" />
                    <input type="number" value={newList.minimum_price_per_kg} onChange={(e) => setNewList({ ...newList, minimum_price_per_kg: Number(e.target.value) })} placeholder="Min ₹/kg" className="px-2 py-2 rounded-xl border border-warm-border" />
                  </div>
                  <label className="flex items-center gap-2 font-semibold">
                    <input type="checkbox" checked={newList.enable_reverse_auction} onChange={(e) => setNewList({ ...newList, enable_reverse_auction: e.target.checked })} />
                    Enable Competitive Reverse Auction
                  </label>
                  <button type="submit" className="w-full py-2.5 rounded-xl bg-forest text-white font-bold">List Produce</button>
                </form>
              </div>
            )}

            <div className={`${userRole === 'farmer' ? 'lg:col-span-8' : 'lg:col-span-12'} bg-white rounded-2xl border border-warm-border p-5 space-y-3`}>
              <h3 className="font-display font-bold text-base">Active Farm Produce Listings &amp; Intelligent Buyer Matching</h3>
              <div className="grid md:grid-cols-2 gap-3 text-xs">
                {listings.map((l) => (
                  <div key={l.id} className="p-3.5 rounded-xl border border-warm-border bg-warm space-y-2">
                    <div className="flex justify-between">
                      <span className="font-bold text-sm text-forest">{l.crop_name} ({l.quality_grade})</span>
                      <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-forest font-bold">{l.status}</span>
                    </div>
                    <div>Farmer: {l.farmer_name} · {l.location_district}, {l.location_state}</div>
                    <div>Available: <strong>{l.available_quantity_kg} kg</strong> · Target: <strong>₹{l.expected_price_per_kg}/kg</strong> (Min ₹{l.minimum_price_per_kg})</div>
                    <button onClick={() => findMatches(l.id)} className="px-3 py-1.5 rounded-lg bg-forest text-white font-bold">
                      Match Suitable Buyers
                    </button>
                  </div>
                ))}
              </div>
              {matches && (
                <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-xs space-y-2">
                  <div className="font-bold text-sm text-forest">Ranked Buyer Matches for {matches.crop_name}</div>
                  {matches.ranked_buyers.map((b: any) => (
                    <div key={b.buyer_user_id} className="p-2.5 bg-white rounded-lg border border-emerald-100 flex justify-between items-center">
                      <div>
                        <div className="font-bold">{b.company_name} ({b.buyer_category}) · {b.distance_km} km</div>
                        <div className="text-gray-600">{b.reasons.join(' · ')}</div>
                      </div>
                      <span className="px-2.5 py-1 rounded-full bg-forest text-white font-bold">{b.match_score}%</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="grid lg:grid-cols-2 gap-6 text-xs">
            {/* Reverse Auctions */}
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
              <h3 className="font-display font-bold text-base flex items-center gap-2"><Gavel className="w-4 h-4 text-forest" /> Live Reverse Auctions</h3>
              {auctions.map((a) => (
                <div key={a.id} className="p-3.5 rounded-xl border border-warm-border bg-warm space-y-2">
                  <div className="flex justify-between font-bold text-sm">
                    <span>{a.crop_name} ({a.available_quantity_kg} kg)</span>
                    <span className="text-forest">Top Bid: ₹{a.highest_bid_per_kg}/kg ({a.status})</span>
                  </div>
                  {a.bids.map((b: any) => (
                    <div key={b.id} className="flex justify-between items-center bg-white p-2 rounded-lg border border-warm-border">
                      <span>{b.buyer_name}: <strong>₹{b.bid_price_per_kg}/kg</strong> ({b.quantity_kg} kg)</span>
                      {a.status === 'Open' && userRole === 'farmer' && (
                        <button onClick={() => awardAuction(a.id, b.id)} className="px-2.5 py-1 rounded bg-forest text-white font-bold">Award Bid</button>
                      )}
                    </div>
                  ))}
                </div>
              ))}
            </div>

            {/* Group Selling & Negotiations */}
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
              <h3 className="font-display font-bold text-base flex items-center gap-2"><Users className="w-4 h-4 text-forest" /> Group Selling Pools (Collective Volume)</h3>
              {groupPools.map((p) => (
                <div key={p.id} className="p-3.5 rounded-xl border border-warm-border bg-warm space-y-1.5">
                  <div className="flex justify-between font-bold">
                    <span>{p.crop_name} Pool — {p.district}</span>
                    <span className="text-forest">{p.total_committed_kg} / {p.target_quantity_kg} kg ({p.status})</span>
                  </div>
                  <div className="text-gray-600">Participants ({p.members.length}): {p.members.map((m: any) => `${m.farmer_name} (${m.quantity_kg}kg)`).join(', ')}</div>
                  {userRole === 'farmer' && p.status === 'Open' && (
                    <button onClick={() => joinPool(p.id)} className="px-3 py-1 rounded bg-leaf text-white font-bold">Join Pool (+300 kg with Consent)</button>
                  )}
                </div>
              ))}
              <form onSubmit={createPool} className="grid grid-cols-3 gap-2 pt-2 border-t border-warm-border">
                <input value={newPool.crop_name} onChange={(e) => setNewPool({ ...newPool, crop_name: e.target.value })} placeholder="Crop" className="px-2 py-1.5 rounded-lg border" />
                <input type="number" value={newPool.target_quantity_kg} onChange={(e) => setNewPool({ ...newPool, target_quantity_kg: Number(e.target.value) })} placeholder="Target kg" className="px-2 py-1.5 rounded-lg border" />
                <button type="submit" className="px-2 py-1.5 rounded-lg bg-forest text-white font-bold">Start Pool</button>
              </form>
            </div>
          </div>

          {/* Negotiations & Confirmed Orders + QR Traceability */}
          <div className="grid lg:grid-cols-2 gap-6 text-xs">
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-2.5">
              <h3 className="font-display font-bold text-base">Active Price Negotiations</h3>
              {negotiations.map((n) => (
                <div key={n.id} className="p-3 rounded-xl border border-warm-border flex justify-between items-center">
                  <div>
                    <div className="font-bold">{n.crop_name} · {n.buyer_name}</div>
                    <div>Offer: <strong>₹{n.offered_price_per_kg}/kg</strong> · {n.quantity_kg} kg · Status: {n.status}</div>
                  </div>
                  {n.status !== 'Accepted' && userRole === 'farmer' && (
                    <button onClick={() => acceptNegotiation(n.id)} className="px-3 py-1.5 rounded-lg bg-forest text-white font-bold">Accept &amp; Order</button>
                  )}
                </div>
              ))}
            </div>

            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-2.5">
              <h3 className="font-display font-bold text-base flex items-center gap-2"><QrCode className="w-4 h-4 text-forest" /> Orders &amp; QR Digital Traceability</h3>
              {orders.map((o) => (
                <div key={o.id} className="p-3 rounded-xl border border-warm-border flex justify-between items-center">
                  <div>
                    <div className="font-bold text-forest">{o.order_code} · {o.crop_name} ({o.quantity_kg} kg)</div>
                    <div>₹{o.total_amount_inr.toLocaleString('en-IN')} · {o.status} · {o.payment_status}</div>
                  </div>
                  {o.traceability_code && (
                    <button onClick={() => viewTrace(o.traceability_code)} className="px-3 py-1.5 rounded-lg bg-leaf-soft text-forest font-bold">
                      View QR Batch
                    </button>
                  )}
                </div>
              ))}
              {traceData && (
                <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 flex gap-3 items-center">
                  {traceData.qr_image_url && <img src={traceData.qr_image_url} alt="Trace QR" className="w-16 h-16 rounded border" />}
                  <div>
                    <div className="font-bold text-forest">{traceData.batch_code} — {traceData.crop_name} ({traceData.quality_grade})</div>
                    <div>Origin: {traceData.origin_district} · Producer: {traceData.producer}</div>
                    <div>Certification: {traceData.organic_certification_status}</div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* LOGISTICS & COLD STORAGE */}
      {activeSubTab === 'logistics' && (
        <div className="space-y-6 text-xs">
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
              <div className="flex justify-between items-center">
                <h3 className="font-display font-bold text-base flex items-center gap-2"><Truck className="w-4 h-4 text-forest" /> Logistics Cost Optimizer</h3>
                <button onClick={loadLogistics} className="px-3 py-1.5 rounded-xl bg-forest text-white font-bold">Compare Vehicles</button>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <label>Cargo (kg)<input type="number" value={cargoKg} onChange={(e) => setCargoKg(Number(e.target.value))} className="w-full mt-1 px-2.5 py-1.5 rounded-xl border" /></label>
                <label>Distance (km)<input type="number" value={distKm} onChange={(e) => setDistKm(Number(e.target.value))} className="w-full mt-1 px-2.5 py-1.5 rounded-xl border" /></label>
              </div>
              {quotes.map((q) => (
                <div key={q.vehicle_id} className="p-3 rounded-xl border border-warm-border bg-warm flex justify-between items-center">
                  <div>
                    <div className="font-bold text-forest">{q.company_name} — {q.vehicle_type}</div>
                    <div>Cap: {q.capacity_kg} kg · {q.has_cold_chain ? 'Cold Chain' : 'Ambient'} · ETA ~{q.estimated_delivery_hours}h</div>
                  </div>
                  <div className="text-right">
                    <div className="font-bold text-sm">₹{q.estimated_cost_inr}</div>
                    <button onClick={() => bookVehicle(q.vehicle_id)} className="mt-1 px-3 py-1 rounded-lg bg-forest text-white font-bold">Book Pickup</button>
                  </div>
                </div>
              ))}
            </div>

            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
              <h3 className="font-display font-bold text-base flex items-center gap-2"><Snowflake className="w-4 h-4 text-forest" /> Nearby Cold Storage Discovery</h3>
              {coldStorages.map((cs) => (
                <div key={cs.id} className="p-3 rounded-xl border border-warm-border bg-warm flex justify-between items-center">
                  <div>
                    <div className="font-bold text-forest">{cs.name} ({cs.distance_km} km)</div>
                    <div>Available: {cs.available_capacity_tons}/{cs.total_capacity_tons} tons · ₹{cs.charge_per_ton_day_inr}/ton/day</div>
                    <div className="text-gray-500">Crops: {cs.supported_crops.join(', ')}</div>
                  </div>
                  <button onClick={() => bookColdStorage(cs.id)} className="px-3 py-1.5 rounded-lg bg-leaf text-white font-bold shrink-0">Reserve 1.5t</button>
                </div>
              ))}
              {transBookings.length > 0 && (
                <div className="pt-2 border-t border-warm-border space-y-1">
                  <div className="font-bold">Your Transport Bookings</div>
                  {transBookings.map((b) => (
                    <div key={b.id} className="flex justify-between">
                      <span>{b.booking_code} ({b.pickup_location} → {b.dropoff_location})</span>
                      <strong>{b.status}</strong>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* MULTILINGUAL AI ASSISTANT, MEMORY, SCHEMES, EXPERTS, COMMUNITY, INPUTS */}
      {activeSubTab === 'assistant' && (
        <div className="space-y-6 text-xs">
          <div className="grid lg:grid-cols-12 gap-6">
            <div className="lg:col-span-7 bg-white rounded-2xl border border-warm-border p-5 space-y-3">
              <div className="flex flex-wrap justify-between items-center gap-2">
                <h3 className="font-display font-bold text-base flex items-center gap-2"><Bot className="w-5 h-5 text-forest" /> Multilingual AI Agricultural Assistant</h3>
                <LanguageSelect />
              </div>
              <div className="h-64 overflow-y-auto space-y-2.5 p-3 rounded-xl bg-warm border border-warm-border">
                {chatLog.length === 0 && (
                  <p className="text-gray-500">Ask about soil NPK, Groundnut water budget, blight symptoms, mandi prices, or government schemes in English, Hindi, Kannada, or Marathi.</p>
                )}
                {chatLog.map((m, idx) => (
                  <div key={idx} className={`p-3 rounded-xl ${m.sender === 'user' ? 'bg-forest text-white ml-8' : 'bg-white border border-warm-border mr-6'}`}>
                    <div className="whitespace-pre-wrap">{m.text}</div>
                    {m.sender === 'assistant' && (
                      <div className="flex items-center justify-between mt-2 pt-1.5 border-t border-warm-border/60 text-[11px] text-gray-500">
                        <span>Sources: {m.citations?.map((c: any) => c.title).join(', ')}</span>
                        <button onClick={() => speakText(m.text)} className="flex items-center gap-1 text-forest font-bold">
                          <Volume2 className="w-3.5 h-3.5" /> Speak
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
              <form onSubmit={sendChat} className="flex gap-2">
                <button type="button" onClick={startVoiceInput} title="Voice Input" className="px-3 py-2 rounded-xl bg-amber-100 text-amber-900 font-bold">
                  <Mic className="w-4 h-4" />
                </button>
                <input value={chatMsg} onChange={(e) => setChatMsg(e.target.value)} placeholder="Ask AgroMind Assistant..." className="flex-1 px-3 py-2 rounded-xl border border-warm-border" />
                <button type="submit" className="px-4 py-2 rounded-xl bg-forest text-white font-bold">Send</button>
              </form>
            </div>

            <div className="lg:col-span-5 bg-white rounded-2xl border border-warm-border p-5 space-y-3">
              <h3 className="font-display font-bold text-base flex items-center gap-2"><ShieldCheck className="w-4 h-4 text-forest" /> Personal Farming Memory (Consent Controlled)</h3>
              {memoryData && (
                <div className="space-y-2">
                  <div className="text-[11px] text-gray-600">Derived Context from your Fields, Lab Reports &amp; Ledger:</div>
                  <ul className="space-y-1 bg-warm p-3 rounded-xl border border-warm-border max-h-44 overflow-y-auto">
                    {memoryData.derived_context.map((line: string, i: number) => (
                      <li key={i}>• {line}</li>
                    ))}
                  </ul>
                  {memoryData.saved_memories.map((m: any) => (
                    <div key={m.id} className="flex justify-between items-center p-2 rounded border">
                      <span><strong>{m.key}:</strong> {m.value}</span>
                      <button onClick={() => deleteMem(m.id)} className="text-red-600"><Trash2 className="w-3.5 h-3.5" /></button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="grid lg:grid-cols-3 gap-6">
            {/* Gov Schemes */}
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-2.5">
              <h3 className="font-display font-bold text-base flex items-center gap-2"><BookOpen className="w-4 h-4 text-forest" /> Gov Schemes &amp; Subsidies</h3>
              <div className="space-y-2 max-h-60 overflow-y-auto">
                {schemes.map((s) => (
                  <div key={s.id} className="p-2.5 rounded-xl bg-warm border border-warm-border space-y-1">
                    <div className="font-bold text-forest">{s.code} — {s.name}</div>
                    <div>{s.benefits}</div>
                    <a href={s.official_url} target="_blank" rel="noreferrer" className="text-leaf font-bold underline">Official Portal →</a>
                  </div>
                ))}
              </div>
            </div>

            {/* Experts + Inputs */}
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-2.5">
              <h3 className="font-display font-bold text-base">Agricultural Experts &amp; Agri Inputs</h3>
              {experts.map((ex) => (
                <div key={ex.expert_id} className="p-2.5 rounded-xl bg-warm border border-warm-border flex justify-between items-center">
                  <div>
                    <div className="font-bold">{ex.full_name}</div>
                    <div className="text-gray-600">{ex.specialization}</div>
                  </div>
                  <button onClick={() => bookExpert(ex.expert_id)} className="px-2.5 py-1 rounded bg-forest text-white font-bold">Consult</button>
                </div>
              ))}
              <div className="pt-2 border-t border-warm-border space-y-1">
                <div className="font-bold">Input Marketplace Price Check</div>
                {inputs.slice(0, 3).map((i) => (
                  <div key={i.id} className="flex justify-between">
                    <span>{i.product_name} ({i.supplier_name})</span>
                    <strong>₹{i.price_inr}</strong>
                  </div>
                ))}
              </div>
            </div>

            {/* Community Network */}
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-2.5">
              <h3 className="font-display font-bold text-base flex items-center gap-2"><MessageSquare className="w-4 h-4 text-forest" /> Farmer Community Network</h3>
              <form onSubmit={submitCommunityPost} className="space-y-1.5">
                <input required value={newPost.title} onChange={(e) => setNewPost({ ...newPost, title: e.target.value })} placeholder="Ask a community question..." className="w-full px-2.5 py-1.5 rounded-lg border" />
                <div className="flex gap-1.5">
                  <input required value={newPost.body} onChange={(e) => setNewPost({ ...newPost, body: e.target.value })} placeholder="Details..." className="flex-1 px-2.5 py-1.5 rounded-lg border" />
                  <button type="submit" className="px-3 py-1.5 rounded-lg bg-forest text-white font-bold">Post</button>
                </div>
              </form>
              <div className="space-y-2 max-h-44 overflow-y-auto">
                {posts.map((p) => (
                  <div key={p.id} className="p-2.5 rounded-xl bg-warm border border-warm-border">
                    <div className="font-bold">{p.title}</div>
                    <div className="text-gray-600">{p.body}</div>
                    <div className="text-[10px] text-gray-500 mt-1">By {p.author_name} ({p.author_role})</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  ))}</LocalizedView>;
};
