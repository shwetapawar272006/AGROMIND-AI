import React, { lazy, Suspense, useEffect, useState } from 'react';
import { LocalizedView, translateCurrent } from '../context/LanguageContext';
import {
  Sprout, LogOut, Bell, Wifi, WifiOff, RefreshCw, Sparkles, MapPin,
  FlaskConical, Bug, CloudRain, IndianRupee, TrendingUp, ShoppingBag,
  Truck, Bot, CheckCircle2, ShieldAlert, Database, Cpu, ClipboardCheck
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest, getOfflineQueue, getToken, syncOfflineQueue } from '../services/api';
import { FieldItem } from '../types';
import { ProvenanceBadge } from '../components/ProvenanceBadge';
import { QRScanner } from '../components/QRScanner';
import { LanguageSelect } from '../components/LanguageSelect';

const downloadAuthenticatedPdf = async (url: string, filename: string) => {
  const token = getToken();
  const response = await fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!response.ok) throw new Error('This PDF is not available to your account.');
  const blobUrl = URL.createObjectURL(await response.blob());
  const anchor = document.createElement('a'); anchor.href = blobUrl; anchor.download = filename; anchor.click();
  URL.revokeObjectURL(blobUrl);
};

const CentralDecisionModule = lazy(() => import('../modules/CentralDecisionModule').then((m) => ({ default: m.CentralDecisionModule })));
const AgronomyModules = lazy(() => import('../modules/AgronomyModules').then((m) => ({ default: m.AgronomyModules })));
const MarketLogisticsAssistantModules = lazy(() => import('../modules/MarketLogisticsAssistantModules').then((m) => ({ default: m.MarketLogisticsAssistantModules })));

export const DashboardShell: React.FC = () => {
  const { user, logout, isOnline } = useAuth();
  const [notifs, setNotifs] = useState<any[]>([]);
  const [unread, setUnread] = useState(0);
  const [showNotifs, setShowNotifs] = useState(false);
  const [offlineQueueCount, setOfflineQueueCount] = useState(getOfflineQueue().length);

  const loadNotifs = async () => {
    try {
      const res = await apiRequest('/api/notifications');
      setNotifs(res.items || []);
      setUnread(res.unread_count || 0);
    } catch {}
  };

  useEffect(() => {
    loadNotifs();
    const token = getToken();
    if (!token) return;
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${window.location.host}/api/notifications/ws/${token}`);
    ws.onmessage = (event) => {
      loadNotifs();
      try {
        const payload = JSON.parse(event.data);
        if (payload.meta?.entity_type === 'soil_booking') {
          window.dispatchEvent(new CustomEvent('agromind:soil-status', { detail: payload.meta }));
        }
      } catch {}
    };
    return () => ws.close();
  }, []);

  const handleSyncOffline = async () => {
    const synced = await syncOfflineQueue();
    setOfflineQueueCount(getOfflineQueue().length);
    if (synced > 0) alert(translateCurrent(`Synchronized ${synced} queued offline record(s) with server.`));
  };

  const markRead = async (id: number) => {
    await apiRequest(`/api/notifications/${id}/read`, { method: 'POST' });
    loadNotifs();
  };

  if (!user) return null;

  return <LocalizedView>{((
    <div className="min-h-screen bg-[#FAF9F5] text-charcoal">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 bg-forest text-white shadow-sm">
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Sprout className="w-5 h-5 text-leaf-bright" />
            <span className="font-display font-bold text-base">AgroMind AI</span>
            <span className="text-[11px] uppercase font-bold px-2 py-0.5 rounded-full bg-white/15 text-amber-300">
              {user.role}
            </span>
          </div>

          <div className="flex items-center gap-3 text-xs">
            <LanguageSelect />
            <span className={`hidden sm:inline-flex items-center gap-1 px-2.5 py-1 rounded-full font-semibold ${isOnline ? 'bg-emerald-900/60 text-emerald-200' : 'bg-amber-500 text-charcoal'}`}>
              {isOnline ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
              {isOnline ? 'Online' : 'Offline PWA Mode'}
            </span>
            {offlineQueueCount > 0 && isOnline && (
              <button onClick={handleSyncOffline} className="px-2.5 py-1 rounded-full bg-gold text-charcoal font-bold flex items-center gap-1">
                <RefreshCw className="w-3 h-3" /> Sync ({offlineQueueCount})
              </button>
            )}

            <div className="relative">
              <button onClick={() => setShowNotifs(!showNotifs)} className="relative p-1.5 rounded-lg hover:bg-white/10">
                <Bell className="w-4 h-4" />
                {unread > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-gold text-charcoal text-[10px] font-bold flex items-center justify-center">
                    {unread}
                  </span>
                )}
              </button>
              {showNotifs && (
                <div className="absolute right-0 mt-2 w-80 bg-white text-charcoal rounded-2xl shadow-xl border border-warm-border p-3 z-50 max-h-80 overflow-y-auto">
                  <div className="font-bold text-xs mb-2 flex justify-between">
                    <span>Real-Time Notifications</span>
                    <button onClick={() => setShowNotifs(false)} className="text-gray-400">Close</button>
                  </div>
                  {notifs.length === 0 ? (
                    <div className="text-xs text-gray-500 py-4 text-center">No notifications yet.</div>
                  ) : (
                    notifs.map((n) => (
                      <div key={n.id} onClick={() => markRead(n.id)} className={`p-2.5 rounded-xl mb-1.5 cursor-pointer border text-xs ${n.is_read ? 'bg-white border-warm-border' : 'bg-emerald-50 border-emerald-200'}`}>
                        <div className="font-bold text-forest">{translateCurrent(n.title)}</div>
                        <div className="text-gray-600">{translateCurrent(n.message)}</div>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>

            <span className="hidden md:inline font-semibold">{user.full_name}</span>
            <button onClick={logout} className="p-1.5 rounded-lg hover:bg-white/10" title="Sign Out">
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-6">
        {user.role === 'farmer' && <FarmerDashboard />}
        {user.role === 'lab' && <LabDashboard />}
        {user.role === 'collection_agent' && <CollectionAgentDashboard />}
        {user.role === 'buyer' && <BuyerDashboard />}
        {user.role === 'transport' && <TransportDashboard />}
        {user.role === 'expert' && <ExpertDashboard />}
        {user.role === 'admin' && <AdminDashboard />}
      </main>
    </div>
  ))}</LocalizedView>;
};

/* ======================== FARMER DASHBOARD ======================== */
const FarmerDashboard: React.FC = () => {
  const [tab, setTab] = useState('central');
  const [fields, setFields] = useState<FieldItem[]>([]);

  const loadFields = async () => {
    const res = await apiRequest('/api/fields');
    setFields(Array.isArray(res) ? res : res.items || []);
  };
  useEffect(() => {
    loadFields();
  }, []);

  const navItems = [
    { id: 'central', label: 'Central AI Plan', icon: Sparkles },
    { id: 'fields', label: 'Fields & Satellite', icon: MapPin },
    { id: 'soil', label: 'Soil Labs (QR/OTP)', icon: FlaskConical },
    { id: 'crops', label: 'Crop, Fert & Yield', icon: Sprout },
    { id: 'disease', label: 'Disease & Pest Map', icon: Bug },
    { id: 'weather', label: 'Weather & Irrigation', icon: CloudRain },
    { id: 'finance', label: 'Profit & Expenses', icon: IndianRupee },
    { id: 'market', label: 'Mandi & Forecast', icon: TrendingUp },
    { id: 'marketplace', label: 'B2B Marketplace', icon: ShoppingBag },
    { id: 'logistics', label: 'Transport & Cold Store', icon: Truck },
    { id: 'assistant', label: 'AI Assistant & Schemes', icon: Bot },
  ];

  return <LocalizedView>{((
    <div className="space-y-6">
      <div className="flex gap-2 overflow-x-auto pb-2">
        {navItems.map((n) => (
          <button
            key={n.id}
            onClick={() => setTab(n.id)}
            className={`shrink-0 px-3.5 py-2 rounded-xl text-xs font-bold flex items-center gap-1.5 border transition ${
              tab === n.id
                ? 'bg-forest text-white border-forest shadow-sm'
                : 'bg-white text-charcoal border-warm-border hover:border-forest'
            }`}
          >
            <n.icon className="w-3.5 h-3.5" />
            {n.label}
          </button>
        ))}
      </div>

      <Suspense fallback={<div className="rounded-2xl border border-warm-border bg-white p-6 text-sm text-gray-600">Loading this module…</div>}>
      {tab === 'central' && <CentralDecisionModule fields={fields} />}
      {['fields', 'satellite', 'soil', 'crops', 'disease', 'weather', 'finance'].includes(tab) && (
        <AgronomyModules fields={fields} onRefreshFields={loadFields} activeSubTab={tab} />
      )}
      </Suspense>
      {['market', 'marketplace', 'logistics', 'assistant'].includes(tab) && (
        <MarketLogisticsAssistantModules activeSubTab={tab} userRole="farmer" />
      )}
    </div>
  ))}</LocalizedView>;
};

/* ======================== LABORATORY DASHBOARD ======================== */
const CollectionAgentDashboard: React.FC = () => {
  const [bookings,setBookings]=useState<any[]>([]); const [qr,setQr]=useState(''); const [otp,setOtp]=useState(''); const [selected,setSelected]=useState<any>(null); const [message,setMessage]=useState(''); const [busy,setBusy]=useState(false);
  const load=async()=>{const res=await apiRequest('/api/soil/bookings');setBookings(Array.isArray(res)?res:[])};
  useEffect(()=>{load()},[]);
  useEffect(()=>{const refresh=(event:Event)=>{if((event as CustomEvent).detail?.entity_type==='soil_booking')load()};window.addEventListener('agromind:soil-status',refresh);return()=>window.removeEventListener('agromind:soil-status',refresh)},[]);
  const scan=async(value=qr)=>{setBusy(true);setMessage('');try{const data=await apiRequest('/api/soil/bookings/scan',{method:'POST',body:JSON.stringify({qr_payload:value})});setSelected(data);setQr(value);setMessage(translateCurrent(`Verified QR for ${data.sample_tag} · ${data.status}`))}catch(e){setMessage(translateCurrent(e instanceof Error?e.message:'QR verification failed'))}finally{setBusy(false)}};
  const collect=async()=>{if(!selected){setMessage('Scan the assigned sample QR first.');return}if(!navigator.geolocation){setMessage('This browser does not support GPS. Collection was not recorded.');return}setBusy(true);setMessage('Requesting device location…');navigator.geolocation.getCurrentPosition(async(pos)=>{try{const result=await apiRequest(`/api/soil/bookings/${selected.booking_id}/verify-qr-otp`,{method:'POST',body:JSON.stringify({qr_payload:qr,otp_code:otp,latitude:pos.coords.latitude,longitude:pos.coords.longitude})});setMessage(translateCurrent(`Collection verified at ${new Date(result.verified_at).toLocaleString()}.`));setOtp('');setSelected({...selected,status:result.status});load()}catch(e){setMessage(translateCurrent(e instanceof Error?e.message:'Collection verification failed'))}finally{setBusy(false)}},(err)=>{setBusy(false);setMessage(translateCurrent(err.code===1?'Location permission was denied. Enable location to verify sample collection.':`Could not get device location: ${err.message}`))},{enableHighAccuracy:true,timeout:15000,maximumAge:0})};
  const transit=async(id:number)=>{try{await apiRequest(`/api/soil/bookings/${id}/status?status_value=${encodeURIComponent('In Transit')}`,{method:'POST'});setMessage('Transit status recorded.');load()}catch(e){setMessage(translateCurrent(e instanceof Error?e.message:'Unable to update status'))}};
  return <LocalizedView>{(<div className="space-y-5"><h2 className="font-display text-2xl font-bold text-forest">Soil Sample Collection</h2>{message&&<div className="rounded-xl border bg-white p-3">{message}</div>}<div className="grid lg:grid-cols-2 gap-5"><section className="rounded-2xl border bg-white p-5 space-y-3"><h3 className="font-bold">My Assigned Samples</h3>{bookings.length===0&&<p className="text-gray-500">No samples are assigned to your account.</p>}{bookings.map((b)=><div key={b.id} className="rounded-xl border p-3 space-y-2"><div className="font-bold">{b.sample_tag} · {b.status}</div><div>{b.field_name} · {b.lab_name}</div>{b.status==='Sample Collected'&&<button disabled={busy} onClick={()=>transit(b.id)} className="rounded-lg bg-forest px-3 py-2 text-white font-bold">Mark In Transit</button>}</div>)}</section><section className="rounded-2xl border bg-white p-5 space-y-3"><h3 className="font-bold">Scan and verify collection</h3><QRScanner onScan={(value)=>{setQr(value);scan(value)}}/><label className="block text-sm">QR token<input value={qr} onChange={e=>setQr(e.target.value)} className="mt-1 w-full rounded-lg border p-2" autoComplete="off" /></label><button onClick={()=>scan()} disabled={busy||!qr} className="rounded-lg bg-forest px-3 py-2 text-white font-bold">Verify QR</button>{selected&&<div className="rounded-lg bg-warm p-3 text-sm"><b>{selected.sample_tag}</b> · {selected.field_name} · {selected.status}</div>}<label className="block text-sm">Farmer pickup OTP<input value={otp} onChange={e=>setOtp(e.target.value)} inputMode="numeric" maxLength={6} className="mt-1 w-full rounded-lg border p-2" /></label><p className="text-xs text-gray-600">Collection requires the farmer’s OTP and current device GPS permission. Denied location means collection is not recorded.</p><button onClick={collect} disabled={busy||!selected||otp.length!==6} className="rounded-lg bg-forest px-3 py-2 text-white font-bold disabled:opacity-50">Verify OTP and record collection</button></section></div></div>)}</LocalizedView>;
};

const LabDashboard: React.FC = () => {
  const [bookings,setBookings]=useState<any[]>([]);const [agents,setAgents]=useState<any[]>([]);const [agentId,setAgentId]=useState('');const [selectedId,setSelectedId]=useState<number|null>(null);const [qr,setQr]=useState('');const [qrResult,setQrResult]=useState<any>(null);const [reportForm,setReportForm]=useState({nitrogen:'',phosphorus:'',potassium:'',ph:'',organic_carbon:'',electrical_conductivity:'',moisture_pct:'',zinc_ppm:'',iron_ppm:'',recommendations_text:''});const [msg,setMsg]=useState('');
  const load=async()=>{const [res,team]=await Promise.all([apiRequest('/api/soil/bookings'),apiRequest('/api/soil/agents')]);setBookings(Array.isArray(res)?res:[]);setAgents(Array.isArray(team)?team:[])};
  useEffect(()=>{load()},[]);
  useEffect(()=>{const refresh=(event:Event)=>{if((event as CustomEvent).detail?.entity_type==='soil_booking')load()};window.addEventListener('agromind:soil-status',refresh);return()=>window.removeEventListener('agromind:soil-status',refresh)},[]);
  const scan=async(value=qr)=>{setMsg('');try{const result=await apiRequest('/api/soil/bookings/scan',{method:'POST',body:JSON.stringify({qr_payload:value})});setQrResult(result);setQr(value);setSelectedId(result.booking_id);setMsg(`Authentic sample QR · ${result.sample_tag} · ${result.status}`)}catch(e){setMsg(translateCurrent(e instanceof Error?e.message:'QR verification failed'))}};
  const act=async(id:number,status:string)=>{try{await apiRequest(`/api/soil/bookings/${id}/status?status_value=${encodeURIComponent(status)}`,{method:'POST'});setMsg(`Sample status updated: ${status}`);load()}catch(e){setMsg(translateCurrent(e instanceof Error?e.message:'Status change failed'))}};
  const assign=async(id:number)=>{if(!agentId){setMsg('Select a collection agent first.');return}try{await apiRequest(`/api/soil/bookings/${id}/assign-agent`,{method:'POST',body:JSON.stringify({agent_id:Number(agentId)})});setMsg('Collection agent assigned.');load()}catch(e){setMsg(translateCurrent(e instanceof Error?e.message:'Agent assignment failed'))}};
  const uploadReport=async(id:number)=>{setMsg('');if(Object.entries(reportForm).some(([k,v])=>k!=='recommendations_text'&&!v.trim())){setMsg('Enter every measured laboratory parameter before generating a report.');return}try{const values=Object.fromEntries(Object.entries(reportForm).map(([k,v])=>[k,k==='recommendations_text'?v:Number(v)]));const result=await apiRequest(`/api/soil/bookings/${id}/report`,{method:'POST',body:JSON.stringify(values)});setMsg(`Verified report SR-${result.report_id} generated. ${result.crop_recommendations_note}`);load()}catch(e){setMsg(translateCurrent(e instanceof Error?e.message:'Report generation failed'))}};
  const uploadAttachment=async(reportId:number,file:File)=>{const form=new FormData();form.append('file',file);try{await apiRequest(`/api/soil/reports/${reportId}/attachment`,{method:'POST',body:form});setMsg('Signed laboratory PDF uploaded to private storage.');load()}catch(e){setMsg(translateCurrent(e instanceof Error?e.message:'PDF upload failed'))}};
  const params:[keyof typeof reportForm,string,string][]=[['nitrogen','Nitrogen','kg/ha'],['phosphorus','Phosphorus','kg/ha'],['potassium','Potassium','kg/ha'],['ph','Soil pH',''],['organic_carbon','Organic Carbon','%'],['electrical_conductivity','Electrical Conductivity','dS/m'],['moisture_pct','Moisture','%'],['zinc_ppm','Zinc','ppm'],['iron_ppm','Iron','ppm']];
  return <LocalizedView>{(<div className="space-y-6 text-sm"><div className="flex justify-between"><h2 className="font-display text-2xl font-bold text-forest flex items-center gap-2"><FlaskConical/> Soil Laboratory Operations</h2><ProvenanceBadge type="Laboratory-Verified Data"/></div>{msg&&<div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-forest">{msg}</div>}<div className="grid lg:grid-cols-2 gap-5"><section className="rounded-2xl border bg-white p-5 space-y-3"><h3 className="font-bold">Assigned Bookings</h3>{bookings.map(b=><div key={b.id} className="rounded-xl border p-3 space-y-2"><div className="flex justify-between gap-2"><b>{b.sample_tag} · {b.field_name}</b><span>{b.status}</span></div><div>{b.booking_code} · {b.lab_name}</div><div className="flex flex-wrap gap-2"><button onClick={()=>setSelectedId(b.id)} className="rounded-lg bg-leaf-soft px-3 py-2 font-bold">Open sample</button>{b.status==='Booked'&&<><select value={agentId} onChange={e=>setAgentId(e.target.value)} className="rounded border px-2"> <option value="">Assign collector…</option>{agents.map(a=><option key={a.id} value={a.id}>{a.full_name}</option>)}</select><button onClick={()=>assign(b.id)} className="rounded-lg bg-forest px-3 py-2 text-white">Assign</button></>}{b.status==='In Transit'&&<button onClick={()=>act(b.id,'Received by Lab')} className="rounded-lg bg-forest px-3 py-2 text-white">Receive sample</button>}{b.status==='Received by Lab'&&<button onClick={()=>act(b.id,'Testing in Progress')} className="rounded-lg bg-forest px-3 py-2 text-white">Start testing</button>}{b.report_pdf_url&&<button onClick={()=>downloadAuthenticatedPdf(b.report_pdf_url,`soil-report-${b.report_id}.pdf`)} className="rounded-lg bg-emerald-50 px-3 py-2 font-bold text-forest">Download report</button>}{b.report_id&&<label className="rounded-lg border px-3 py-2 font-bold text-forest cursor-pointer">{b.lab_attachment_available?'Replace signed PDF':'Upload signed lab PDF'}<input type="file" accept="application/pdf,.pdf" className="sr-only" onChange={e=>{const file=e.target.files?.[0];if(file)uploadAttachment(b.report_id,file)}}/></label>}</div></div>)}</section><section className="rounded-2xl border bg-white p-5 space-y-3"><h3 className="font-bold">Authenticate sample QR</h3><QRScanner onScan={(value)=>{setQr(value);scan(value)}}/><input value={qr} onChange={e=>setQr(e.target.value)} placeholder="QR value from sample tag" className="w-full rounded-lg border p-2" autoComplete="off"/><button onClick={()=>scan()} disabled={!qr} className="rounded-lg bg-forest px-3 py-2 text-white font-bold">Verify QR with backend</button>{qrResult&&<div className="rounded-lg bg-warm p-3">{qrResult.sample_tag} · {qrResult.status} · {qrResult.field_name}</div>}<p className="text-xs text-gray-600">The backend checks the signed-in lab assignment and QR expiry. Collection OTP verification is performed by the assigned field agent.</p></section></div>{selectedId&&<section className="rounded-2xl border bg-white p-5 space-y-4"><h3 className="font-bold">Verified laboratory measurements · Booking #{selectedId}</h3><p className="text-xs text-gray-600">Enter the values from this sample’s laboratory analysis. The system does not fill or invent test results.</p><div className="grid sm:grid-cols-3 gap-3">{params.map(([key,label,unit])=><label key={key} className="text-xs">{label}{unit&&` (${unit})`}<input type="number" step="any" value={reportForm[key]} onChange={e=>setReportForm(v=>({...v,[key]:e.target.value}))} className="mt-1 w-full rounded-lg border p-2"/></label>)}</div><label className="block text-xs">Lab notes (optional)<textarea value={reportForm.recommendations_text} onChange={e=>setReportForm(v=>({...v,recommendations_text:e.target.value}))} className="mt-1 w-full rounded-lg border p-2"/></label><button onClick={()=>uploadReport(selectedId)} className="rounded-xl bg-forest px-4 py-3 font-bold text-white">Generate and publish verified digital soil report</button></section>}</div>)}</LocalizedView>;
};

/* ======================== BUYER DASHBOARD ======================== */
const BuyerDashboard: React.FC = () => {
  const [listings, setListings] = useState<any[]>([]);
  const [auctions, setAuctions] = useState<any[]>([]);
  const [orders, setOrders] = useState<any[]>([]);
  const [bidPrice, setBidPrice] = useState<Record<number, number>>({});
  const [reqForm, setReqForm] = useState({ crop_name: 'Groundnut', required_quantity_kg: 1200, max_price_per_kg: 72, delivery_location: 'Bengaluru' });

  const load = async () => {
    const [ls, auc, ords] = await Promise.all([
      apiRequest('/api/marketplace/listings'),
      apiRequest('/api/marketplace/auctions'),
      apiRequest('/api/marketplace/orders'),
    ]);
    setListings(Array.isArray(ls) ? ls : ls.items || []);
    setAuctions(Array.isArray(auc) ? auc : auc.items || []);
    setOrders(Array.isArray(ords) ? ords : ords.items || []);
  };
  useEffect(() => { load(); }, []);

  const placeOrder = async (l: any) => {
    await apiRequest('/api/marketplace/orders', {
      method: 'POST',
      body: JSON.stringify({ listing_id: l.id, quantity_kg: Math.min(500, l.available_quantity_kg), agreed_price_per_kg: l.expected_price_per_kg }),
    });
    load();
  };

  const sendOffer = async (l: any) => {
    await apiRequest('/api/marketplace/negotiations', {
      method: 'POST',
      body: JSON.stringify({ listing_id: l.id, offered_price_per_kg: l.expected_price_per_kg - 2, quantity_kg: Math.min(500, l.available_quantity_kg), message: 'Offer from verified buyer' }),
    });
    alert(translateCurrent('Offer sent to farmer!'));
  };

  const submitBid = async (a: any) => {
    const p = bidPrice[a.id] || a.highest_bid_per_kg + 2;
    await apiRequest(`/api/marketplace/auctions/${a.id}/bids`, {
      method: 'POST',
      body: JSON.stringify({ bid_price_per_kg: p, quantity_kg: a.available_quantity_kg }),
    });
    load();
  };

  const payTestMode = async (orderId: number) => {
    const res = await apiRequest(`/api/marketplace/orders/${orderId}/pay-test`, { method: 'POST' });
    alert(translateCurrent(`${res.status} (${res.transaction_ref})`));
    load();
  };

  const postRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/api/marketplace/buyer-requests', { method: 'POST', body: JSON.stringify(reqForm) });
    alert(translateCurrent('Purchase request published!'));
  };

  return <LocalizedView>{((
    <div className="space-y-6 text-xs">
      <h2 className="font-display text-2xl font-bold text-forest flex items-center gap-2"><ShoppingBag className="w-6 h-6" /> Buyer Procurement &amp; Reverse Auction Hub</h2>

      <form onSubmit={postRequest} className="bg-white rounded-2xl border border-warm-border p-4 grid sm:grid-cols-5 gap-2 items-center">
        <input value={reqForm.crop_name} onChange={(e) => setReqForm({ ...reqForm, crop_name: e.target.value })} placeholder="Crop Needed" className="px-3 py-2 rounded-xl border" />
        <input type="number" value={reqForm.required_quantity_kg} onChange={(e) => setReqForm({ ...reqForm, required_quantity_kg: Number(e.target.value) })} placeholder="Qty kg" className="px-3 py-2 rounded-xl border" />
        <input type="number" value={reqForm.max_price_per_kg} onChange={(e) => setReqForm({ ...reqForm, max_price_per_kg: Number(e.target.value) })} placeholder="Max ₹/kg" className="px-3 py-2 rounded-xl border" />
        <input value={reqForm.delivery_location} onChange={(e) => setReqForm({ ...reqForm, delivery_location: e.target.value })} placeholder="Delivery City" className="px-3 py-2 rounded-xl border" />
        <button type="submit" className="py-2 rounded-xl bg-forest text-white font-bold">Post Purchase Request</button>
      </form>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
          <h3 className="font-display font-bold text-base">Available Farmer Produce</h3>
          {listings.map((l) => (
            <div key={l.id} className="p-3 rounded-xl border border-warm-border bg-warm flex justify-between items-center gap-2">
              <div>
                <div className="font-bold text-sm text-forest">{l.crop_name} ({l.quality_grade}) — {l.available_quantity_kg} kg</div>
                <div>Farmer: {l.farmer_name} · {l.location_district} · ₹{l.expected_price_per_kg}/kg</div>
              </div>
              <div className="flex gap-1.5 shrink-0">
                <button onClick={() => sendOffer(l)} className="px-2.5 py-1.5 rounded-lg border border-forest text-forest font-bold">Negotiate</button>
                <button onClick={() => placeOrder(l)} className="px-2.5 py-1.5 rounded-lg bg-forest text-white font-bold">Order 500kg</button>
              </div>
            </div>
          ))}
        </div>

        <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
          <h3 className="font-display font-bold text-base">Reverse Auctions &amp; Orders (Test-Mode Payments)</h3>
          {auctions.map((a) => (
            <div key={a.id} className="p-3 rounded-xl border border-warm-border bg-warm space-y-2">
              <div className="flex justify-between font-bold">
                <span>{a.crop_name} ({a.available_quantity_kg} kg)</span>
                <span className="text-forest">Highest Bid: ₹{a.highest_bid_per_kg}/kg</span>
              </div>
              {a.status === 'Open' && (
                <div className="flex gap-2">
                  <input type="number" value={bidPrice[a.id] ?? a.highest_bid_per_kg + 2} onChange={(e) => setBidPrice({ ...bidPrice, [a.id]: Number(e.target.value) })} className="w-28 px-2.5 py-1.5 rounded-lg border bg-white" />
                  <button onClick={() => submitBid(a)} className="px-3 py-1.5 rounded-lg bg-gold text-charcoal font-bold">Place Competitive Bid</button>
                </div>
              )}
            </div>
          ))}

          {orders.map((o) => (
            <div key={o.id} className="p-3 rounded-xl border border-warm-border flex justify-between items-center">
              <div>
                <div className="font-bold">{o.order_code} · {o.crop_name} (₹{o.total_amount_inr.toLocaleString('en-IN')})</div>
                <div className="text-gray-600">{o.status} · {o.payment_status}</div>
              </div>
              {o.payment_status === 'Pending' && (
                <button onClick={() => payTestMode(o.id)} className="px-3 py-1.5 rounded-lg bg-forest text-white font-bold">
                  Simulate Pay (Test Mode)
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  ))}</LocalizedView>;
};

/* ======================== TRANSPORT DASHBOARD ======================== */
const TransportDashboard: React.FC = () => {
  const [bookings, setBookings] = useState<any[]>([]);
  const [veh, setVeh] = useState({ vehicle_type: 'Mini Truck', registration_number: 'KA-01-AG-9911', capacity_kg: 2000, rate_per_km_inr: 22, has_cold_chain: false });

  const load = async () => {
    const res = await apiRequest('/api/logistics/bookings');
    setBookings(Array.isArray(res) ? res : res.items || []);
  };
  useEffect(() => { load(); }, []);

  const addVeh = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/api/logistics/vehicles', { method: 'POST', body: JSON.stringify(veh) });
    alert(translateCurrent('Vehicle registered!'));
  };

  const updateStatus = async (id: number, statusValue: string) => {
    await apiRequest(`/api/logistics/bookings/${id}/status?status_value=${encodeURIComponent(statusValue)}`, { method: 'POST' });
    load();
  };

  return <LocalizedView>{((
    <div className="space-y-6 text-xs">
      <h2 className="font-display text-2xl font-bold text-forest flex items-center gap-2"><Truck className="w-6 h-6" /> Transport &amp; Fleet Operations Dashboard</h2>
      <div className="grid lg:grid-cols-12 gap-6">
        <form onSubmit={addVeh} className="lg:col-span-4 bg-white rounded-2xl border border-warm-border p-5 space-y-2.5">
          <h3 className="font-display font-bold text-base">Register Vehicle</h3>
          <input value={veh.vehicle_type} onChange={(e) => setVeh({ ...veh, vehicle_type: e.target.value })} placeholder="Vehicle Type" className="w-full px-3 py-2 rounded-xl border" />
          <input value={veh.registration_number} onChange={(e) => setVeh({ ...veh, registration_number: e.target.value })} placeholder="Registration #" className="w-full px-3 py-2 rounded-xl border" />
          <div className="grid grid-cols-2 gap-2">
            <input type="number" value={veh.capacity_kg} onChange={(e) => setVeh({ ...veh, capacity_kg: Number(e.target.value) })} placeholder="Capacity kg" className="px-3 py-2 rounded-xl border" />
            <input type="number" value={veh.rate_per_km_inr} onChange={(e) => setVeh({ ...veh, rate_per_km_inr: Number(e.target.value) })} placeholder="₹/km" className="px-3 py-2 rounded-xl border" />
          </div>
          <label className="flex items-center gap-2 font-semibold">
            <input type="checkbox" checked={veh.has_cold_chain} onChange={(e) => setVeh({ ...veh, has_cold_chain: e.target.checked })} />
            Refrigerated Cold-Chain Equipped
          </label>
          <button type="submit" className="w-full py-2.5 rounded-xl bg-forest text-white font-bold">Add Vehicle</button>
        </form>

        <div className="lg:col-span-8 bg-white rounded-2xl border border-warm-border p-5 space-y-3">
          <h3 className="font-display font-bold text-base">Pickup &amp; Delivery Queue</h3>
          {bookings.length === 0 ? (
            <p className="text-gray-500">No transport bookings assigned yet.</p>
          ) : (
            bookings.map((b) => (
              <div key={b.id} className="p-3.5 rounded-xl border border-warm-border bg-warm flex flex-wrap justify-between items-center gap-2">
                <div>
                  <div className="font-bold text-forest">{b.booking_code} · {b.pickup_location} → {b.dropoff_location}</div>
                  <div>{b.cargo_weight_kg} kg · {b.distance_km} km · ₹{b.estimated_cost_inr} · Status: <strong>{b.status}</strong></div>
                </div>
                <div className="flex gap-1.5">
                  {['Accepted', 'Picked Up', 'In Transit', 'Delivered'].map((st) => (
                    <button key={st} onClick={() => updateStatus(b.id, st)} className="px-2.5 py-1 rounded bg-white border border-warm-border hover:bg-forest hover:text-white font-bold">
                      {st}
                    </button>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  ))}</LocalizedView>;
};

/* ======================== EXPERT DASHBOARD ======================== */
const ExpertDashboard: React.FC = () => {
  const [consults, setConsults] = useState<any[]>([]);
  const [pests, setPests] = useState<any[]>([]);
  const [replies, setReplies] = useState<Record<number, string>>({});

  const load = async () => {
    const [c, p] = await Promise.all([
      apiRequest('/api/experts/consultations'),
      apiRequest('/api/pests/outbreak-map'),
    ]);
    setConsults(Array.isArray(c) ? c : c.items || []);
    setPests(p.reports || []);
  };
  useEffect(() => { load(); }, []);

  const respond = async (id: number) => {
    await apiRequest(`/api/experts/consultations/${id}/respond?response_text=${encodeURIComponent(replies[id] || 'Follow ICAR integrated pest and nutrient management guidance.')}`, { method: 'POST' });
    load();
  };

  const verifyPest = async (id: number) => {
    await apiRequest(`/api/pests/reports/${id}/verify?status_value=Expert%20Verified`, { method: 'POST' });
    load();
  };

  return <LocalizedView>{((
    <div className="space-y-6 text-xs">
      <h2 className="font-display text-2xl font-bold text-forest flex items-center gap-2"><ClipboardCheck className="w-6 h-6" /> Agricultural Expert Advisory Dashboard</h2>
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
          <h3 className="font-display font-bold text-base">Farmer Consultation Requests</h3>
          {consults.length === 0 ? <p className="text-gray-500">No pending consultation requests.</p> : consults.map((c) => (
            <div key={c.id} className="p-3 rounded-xl border border-warm-border bg-warm space-y-2">
              <div className="font-bold text-forest">{c.topic} ({c.status})</div>
              <div>{c.description}</div>
              {c.status !== 'Completed' && (
                <div className="flex gap-2">
                  <input value={replies[c.id] || ''} onChange={(e) => setReplies({ ...replies, [c.id]: e.target.value })} placeholder="Write agronomic recommendation..." className="flex-1 px-2.5 py-1.5 rounded-lg border bg-white" />
                  <button onClick={() => respond(c.id)} className="px-3 py-1.5 rounded-lg bg-forest text-white font-bold">Send Advisory</button>
                </div>
              )}
            </div>
          ))}
        </div>

        <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
          <h3 className="font-display font-bold text-base">Community Pest Sighting Verification</h3>
          {pests.map((p) => (
            <div key={p.id} className="p-3 rounded-xl border border-warm-border bg-warm flex justify-between items-center">
              <div>
                <div className="font-bold">{p.pest_name} on {p.crop_name} — {p.district}</div>
                <div className="text-gray-600">{p.verification_status} · {p.description}</div>
              </div>
              {p.verification_status === 'Unverified' && (
                <button onClick={() => verifyPest(p.id)} className="px-3 py-1.5 rounded-lg bg-forest text-white font-bold">Verify &amp; Alert</button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  ))}</LocalizedView>;
};

/* ======================== ADMIN DASHBOARD ======================== */
const AdminDashboard: React.FC = () => {
  const [analytics, setAnalytics] = useState<any>(null);
  const [datasets, setDatasets] = useState<any[]>([]);
  const [models, setModels] = useState<any[]>([]);
  const [alertText, setAlertText] = useState({ title: '', message: '', district: '' });

  const load = async () => {
    const [an, ds, md] = await Promise.all([
      apiRequest('/api/admin/analytics'),
      apiRequest('/api/admin/datasets'),
      apiRequest('/api/admin/models'),
    ]);
    setAnalytics(an);
    setDatasets(Array.isArray(ds) ? ds : ds.items || []);
    setModels(Array.isArray(md) ? md : md.items || []);
  };
  useEffect(() => { load(); }, []);

  const broadcastAlert = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiRequest('/api/admin/emergency-alert', {
      method: 'POST',
      body: JSON.stringify({ ...alertText, district: alertText.district || null }),
    });
    alert(translateCurrent(`Emergency alert broadcasted to ${res.notified_users} users!`));
    setAlertText({ title: '', message: '', district: '' });
  };

  return <LocalizedView>{((
    <div className="space-y-6 text-xs">
      <h2 className="font-display text-2xl font-bold text-forest flex items-center gap-2"><ShieldAlert className="w-6 h-6" /> Admin Governance, Datasets &amp; Model Registry</h2>

      {analytics && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <div className="bg-white p-4 rounded-2xl border border-warm-border">Fields<strong className="block text-xl text-forest">{analytics.total_fields}</strong></div>
          <div className="bg-white p-4 rounded-2xl border border-warm-border">Soil Bookings<strong className="block text-xl text-forest">{analytics.total_soil_bookings}</strong></div>
          <div className="bg-white p-4 rounded-2xl border border-warm-border">Active Listings<strong className="block text-xl text-forest">{analytics.active_listings}</strong></div>
          <div className="bg-white p-4 rounded-2xl border border-warm-border">Total Orders<strong className="block text-xl text-forest">{analytics.total_orders}</strong></div>
          <div className="bg-white p-4 rounded-2xl border border-warm-border">GMV<strong className="block text-xl text-forest">₹{analytics.gross_merchandise_value_inr.toLocaleString('en-IN')}</strong></div>
        </div>
      )}

      <form onSubmit={broadcastAlert} className="bg-white rounded-2xl border border-warm-border p-4 grid sm:grid-cols-4 gap-2">
        <input required value={alertText.title} onChange={(e) => setAlertText({ ...alertText, title: e.target.value })} placeholder="Emergency Alert Title" className="px-3 py-2 rounded-xl border" />
        <input required value={alertText.message} onChange={(e) => setAlertText({ ...alertText, message: e.target.value })} placeholder="Advisory Message" className="px-3 py-2 rounded-xl border" />
        <input value={alertText.district} onChange={(e) => setAlertText({ ...alertText, district: e.target.value })} placeholder="District (or blank = All)" className="px-3 py-2 rounded-xl border" />
        <button type="submit" className="py-2 rounded-xl bg-red-700 text-white font-bold">Broadcast Emergency Alert</button>
      </form>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-2.5">
          <h3 className="font-display font-bold text-base flex items-center gap-2"><Database className="w-4 h-4 text-forest" /> Dataset Registry ({datasets.length})</h3>
          <div className="max-h-72 overflow-y-auto space-y-2">
            {datasets.map((d) => (
              <div key={d.id} className="p-3 rounded-xl bg-warm border border-warm-border space-y-1">
                <div className="font-bold text-forest">{d.dataset_name} ({d.num_records.toLocaleString()} records)</div>
                <div className="text-gray-600">License: {d.license_name} · Status: {d.preprocessing_status}</div>
                <div className="text-[10px] text-gray-500 truncate">SHA256: {d.sha256}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-2.5">
          <h3 className="font-display font-bold text-base flex items-center gap-2"><Cpu className="w-4 h-4 text-forest" /> Trained Model Registry ({models.length})</h3>
          <div className="max-h-72 overflow-y-auto space-y-2">
            {models.map((m) => (
              <div key={m.id} className="p-3 rounded-xl bg-warm border border-warm-border space-y-1">
                <div className="font-bold text-forest">{m.model_name} (v{m.model_version})</div>
                <div className="text-gray-600">Metrics: <code className="text-[11px]">{JSON.stringify(m.evaluation_metrics)}</code></div>
                <div className="text-[11px] text-amber-900">Limitation: {m.known_limitations}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  ))}</LocalizedView>;
};
