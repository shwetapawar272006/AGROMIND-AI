import React, { useEffect, useState } from 'react';
import { LocalizedView } from '../context/LanguageContext';
import {
  FlaskConical, Sprout, Satellite, Bug, CloudRain, Droplets,
  IndianRupee, Upload, MapPin, CheckCircle2, AlertTriangle, RefreshCw, QrCode
} from 'lucide-react';
import {
  LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, BarChart, Bar, Legend, CartesianGrid
} from 'recharts';
import { apiRequest, getToken } from '../services/api';
import { FieldItem } from '../types';
import { ProvenanceBadge } from '../components/ProvenanceBadge';
import { AgroMap } from '../components/AgroMap';

const downloadPrivateSoilAttachment = async (reportId: number) => {
  const token = getToken();
  const response = await fetch(`/api/soil/reports/${reportId}/attachment`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!response.ok) throw new Error('Signed laboratory attachment is unavailable for this account.');
  const blobUrl = URL.createObjectURL(await response.blob());
  const anchor = document.createElement('a'); anchor.href = blobUrl; anchor.download = `soil-report-${reportId}-lab.pdf`; anchor.click();
  URL.revokeObjectURL(blobUrl);
};

const downloadPrivateSoilReport = async (reportId: number) => {
  const token = getToken();
  const response = await fetch(`/api/soil/reports/${reportId}/pdf`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!response.ok) throw new Error('Soil report is unavailable for this account.');
  const blobUrl = URL.createObjectURL(await response.blob());
  const anchor = document.createElement('a'); anchor.href = blobUrl; anchor.download = `soil-report-${reportId}.pdf`; anchor.click();
  URL.revokeObjectURL(blobUrl);
};

export const AgronomyModules: React.FC<{
  fields: FieldItem[];
  onRefreshFields: () => void;
  activeSubTab: string;
}> = ({ fields, onRefreshFields, activeSubTab }) => {
  const [selectedFieldId, setSelectedFieldId] = useState<number>(fields[0]?.id || 0);
  const selectedField = fields.find((f) => f.id === selectedFieldId) || fields[0];

  useEffect(() => {
    if (fields.length && !fields.find((f) => f.id === selectedFieldId)) {
      setSelectedFieldId(fields[0].id);
    }
  }, [fields]);

  // --- Field Creation ---
  const [newField, setNewField] = useState({ name: '', area_acres: 2.0, soil_type: 'Red Loam', water_availability: 'medium', district: 'Mandya', state: 'Karnataka', latitude: 12.5218, longitude: 76.8951 });
  const createField = async (e: React.FormEvent) => {
    e.preventDefault();
    const poly = {
      type: 'Polygon',
      coordinates: [[[newField.longitude - 0.002, newField.latitude - 0.002], [newField.longitude + 0.002, newField.latitude - 0.002], [newField.longitude + 0.002, newField.latitude + 0.002], [newField.longitude - 0.002, newField.latitude + 0.002], [newField.longitude - 0.002, newField.latitude - 0.002]]],
    };
    await apiRequest('/api/fields', { method: 'POST', body: JSON.stringify({ ...newField, boundary_geojson: poly }), offlineLabel: 'Register Field' });
    setNewField({ ...newField, name: '' });
    onRefreshFields();
  };

  // --- Module 2: Soil Network ---
  const [labs, setLabs] = useState<any[]>([]);
  const [bookings, setBookings] = useState<any[]>([]);
  const [bookingOtp, setBookingOtp] = useState<Record<number, string>>({});
  const [bookingQr, setBookingQr] = useState<Record<number, string>>({});
  const [soilEvo, setSoilEvo] = useState<any>(null);
  const [soilGridsRef, setSoilGridsRef] = useState<any>(null);

  const loadSoilData = async () => {
    const lat = selectedField?.latitude || 12.52;
    const lon = selectedField?.longitude || 76.89;
    const [labRes, bkRes] = await Promise.all([
      apiRequest(`/api/soil/labs/nearby?lat=${lat}&lon=${lon}`),
      apiRequest('/api/soil/bookings'),
    ]);
    setLabs(labRes.labs || []);
    setBookings(Array.isArray(bkRes) ? bkRes : bkRes.items || []);
    if (selectedField) {
      const evo = await apiRequest(`/api/soil/fields/${selectedField.id}/evolution`);
      setSoilEvo(evo);
    }
  };

  const bookLab = async (labId: number) => {
    if (!selectedField) return;
    const booking = await apiRequest('/api/soil/bookings', {
      method: 'POST',
      body: JSON.stringify({ field_id: selectedField.id, lab_id: labId }),
    });
    setBookingOtp((current) => ({ ...current, [booking.id]: booking.otp_code }));
    setBookingQr((current) => ({ ...current, [booking.id]: booking.qr_image_data }));
    loadSoilData();
  };

  const issuePickupOtp = async (bookingId: number) => {
    const issued = await apiRequest(`/api/soil/bookings/${bookingId}/otp`, { method: 'POST' });
    setBookingOtp((current) => ({ ...current, [bookingId]: issued.otp_code }));
    setBookingQr((current) => ({ ...current, [bookingId]: issued.qr_image_data }));
  };

  const fetchSoilGrids = async () => {
    if (!selectedField) return;
    const res = await apiRequest(`/api/soil/reference?lat=${selectedField.latitude}&lon=${selectedField.longitude}&district=${selectedField.district}`);
    setSoilGridsRef(res);
  };

  // --- Module 1, 8, 9: Crop, Fertilizer, Yield ---
  const [cropForm, setCropForm] = useState({ nitrogen: 90, phosphorus: 42, potassium: 43, ph: 6.5, rainfall: 140, season: 'kharif', water_availability: 'medium' });
  const [cropRec, setCropRec] = useState<any>(null);
  const [fertRec, setFertRec] = useState<any>(null);
  const [yieldRes, setYieldRes] = useState<any>(null);
  const [rotationRes, setRotationRes] = useState<any>(null);
  const [harvestPred, setHarvestPred] = useState<any>(null);

  const runCropAi = async () => {
    const res = await apiRequest('/api/crops/recommend', {
      method: 'POST',
      body: JSON.stringify({
        field_id: selectedField?.id,
        ...cropForm,
        district: selectedField?.district || 'Mandya',
        area_acres: selectedField?.area_acres || 2.0,
        soil_type: selectedField?.soil_type || 'Red Loam',
      }),
    });
    setCropRec(res);
  };

  const runFertAi = async () => {
    const res = await apiRequest('/api/fertilizer/recommend', {
      method: 'POST',
      body: JSON.stringify({
        field_id: selectedField?.id,
        crop_type: selectedField?.current_crop || 'Maize',
        nitrogen: selectedField?.latest_n || cropForm.nitrogen,
        phosphorus: selectedField?.latest_p || cropForm.phosphorus,
        potassium: selectedField?.latest_k || cropForm.potassium,
        ph: selectedField?.latest_ph || cropForm.ph,
      }),
    });
    setFertRec(res);
  };

  const runYieldAi = async () => {
    const res = await apiRequest('/api/yield/predict', {
      method: 'POST',
      body: JSON.stringify({
        field_id: selectedField?.id,
        state: selectedField?.state || 'Karnataka',
        district: selectedField?.district || 'Mandya',
        season: 'Kharif',
        crop: selectedField?.current_crop || 'Maize',
        area_acres: selectedField?.area_acres || 2.0,
      }),
    });
    setYieldRes(res);
    if (selectedField) {
      const [rot, har] = await Promise.all([
        apiRequest('/api/agronomy/rotation-plan', { method: 'POST', body: JSON.stringify({ previous_crop: selectedField.current_crop || 'Maize', water_availability: selectedField.water_availability }) }),
        apiRequest(`/api/agronomy/harvest-prediction/${selectedField.id}`),
      ]);
      setRotationRes(rot);
      setHarvestPred(har);
    }
  };

  // --- Module 3: Satellite ---
  const [satData, setSatData] = useState<any>(null);
  const loadSatellite = async () => {
    if (!selectedField) return;
    const res = await apiRequest(`/api/satellite/fields/${selectedField.id}/observations`);
    setSatData(res);
  };

  // --- Module 4 & 5: Disease & Pest ---
  const [diseaseRes, setDiseaseRes] = useState<any>(null);
  const [diseaseHist, setDiseaseHist] = useState<any[]>([]);
  const [pestRes, setPestRes] = useState<any>(null);
  const [outbreakMap, setOutbreakMap] = useState<any>(null);
  const [pestForm, setPestForm] = useState({ crop_name: 'Tomato', pest_name: 'Whitefly', severity: 'medium', description: '' });

  const uploadDiseaseLeaf = async (file: File) => {
    const fd = new FormData();
    fd.append('image', file);
    if (selectedField) fd.append('field_id', String(selectedField.id));
    const res = await apiRequest('/api/disease/detect', { method: 'POST', body: fd });
    setDiseaseRes(res);
    const hist = await apiRequest('/api/disease/history');
    setDiseaseHist(Array.isArray(hist) ? hist : hist.items || []);
  };

  const uploadPestImage = async (file: File) => {
    const fd = new FormData();
    fd.append('image', file);
    const res = await apiRequest('/api/pests/detect', { method: 'POST', body: fd });
    setPestRes(res);
    setPestForm((p) => ({ ...p, pest_name: res.pest_name }));
  };

  const submitPestReport = async (e: React.FormEvent) => {
    e.preventDefault();
    const fd = new FormData();
    fd.append('crop_name', pestForm.crop_name);
    fd.append('pest_name', pestForm.pest_name);
    fd.append('severity', pestForm.severity);
    fd.append('district', selectedField?.district || 'Mandya');
    fd.append('latitude', String(selectedField?.latitude || 12.52));
    fd.append('longitude', String(selectedField?.longitude || 76.89));
    fd.append('description', pestForm.description);
    await apiRequest('/api/pests/report', { method: 'POST', body: fd });
    setPestForm({ ...pestForm, description: '' });
    const mp = await apiRequest('/api/pests/outbreak-map');
    setOutbreakMap(mp);
  };

  // --- Module 6 & 7: Weather, Irrigation, IoT ---
  const [weather, setWeather] = useState<any>(null);
  const [irrigPlan, setIrrigPlan] = useState<any>(null);
  const [waterBudgetRes, setWaterBudgetRes] = useState<any>(null);
  const [availWaterLiters, setAvailWaterLiters] = useState(2500000);
  const [iotData, setIotData] = useState<any>(null);

  const loadWeatherAndIot = async () => {
    const lat = selectedField?.latitude || 12.52;
    const lon = selectedField?.longitude || 76.89;
    const w = await apiRequest(`/api/weather?lat=${lat}&lon=${lon}&district=${selectedField?.district || 'Mandya'}&crop_name=${selectedField?.current_crop || 'Groundnut'}`);
    setWeather(w);
    if (selectedField) {
      const iot = await apiRequest(`/api/irrigation/iot-devices/${selectedField.id}`);
      setIotData(iot);
    }
  };

  const runIrrigation = async () => {
    if (!selectedField) return;
    const res = await apiRequest('/api/irrigation/plan', {
      method: 'POST',
      body: JSON.stringify({ field_id: selectedField.id, crop_name: selectedField.current_crop || 'Groundnut', crop_stage: 'vegetative', irrigation_method: selectedField.irrigation_type || 'Drip' }),
    });
    setIrrigPlan(res);
  };

  const runWaterBudget = async () => {
    const res = await apiRequest('/api/irrigation/water-budget-simulator', {
      method: 'POST',
      body: JSON.stringify({ available_water_liters: availWaterLiters, area_acres: selectedField?.area_acres || 2.0, irrigation_method: 'Drip' }),
    });
    setWaterBudgetRes(res);
  };

  // --- Module 10: Finance, Cost Simulator & Expenses ---
  const [simRes, setSimRes] = useState<any>(null);
  const [expSummary, setExpSummary] = useState<any>(null);
  const [expForm, setExpForm] = useState({ crop_name: 'Groundnut', category: 'fertilizer', amount_inr: 1500, notes: '' });

  const loadFinance = async () => {
    const [sim, sum] = await Promise.all([
      apiRequest('/api/finance/simulate', { method: 'POST', body: JSON.stringify({ area_acres: selectedField?.area_acres || 2.0, crops: ['Groundnut', 'Maize', 'Tomato', 'Onion'] }) }),
      apiRequest('/api/finance/expenses/summary'),
    ]);
    setSimRes(sim);
    setExpSummary(sum);
  };

  const addExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/api/finance/expenses', {
      method: 'POST',
      body: JSON.stringify({ field_id: selectedField?.id, ...expForm }),
      offlineLabel: 'Record Farming Expense',
    });
    setExpForm({ ...expForm, notes: '' });
    loadFinance();
  };

  useEffect(() => {
    if (activeSubTab === 'soil') loadSoilData();
    if (activeSubTab === 'satellite') loadSatellite();
    if (activeSubTab === 'weather') loadWeatherAndIot();
    if (activeSubTab === 'finance') loadFinance();
    if (activeSubTab === 'disease') {
      apiRequest('/api/disease/history').then((h) => setDiseaseHist(Array.isArray(h) ? h : h.items || [])).catch(() => {});
      apiRequest('/api/pests/outbreak-map').then(setOutbreakMap).catch(() => {});
    }
  }, [activeSubTab, selectedFieldId]);

  useEffect(() => {
    const onSoilStatus = (event: Event) => {
      const detail = (event as CustomEvent).detail;
      if (detail?.entity_type === 'soil_booking' && activeSubTab === 'soil') loadSoilData();
    };
    window.addEventListener('agromind:soil-status', onSoilStatus);
    return () => window.removeEventListener('agromind:soil-status', onSoilStatus);
  }, [activeSubTab, selectedFieldId]);

  return <LocalizedView>{((
    <div className="space-y-6">
      {/* Field Selector Header */}
      <div className="bg-white rounded-2xl border border-warm-border p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs">
          <MapPin className="w-4 h-4 text-forest" />
          <span className="font-bold">Active Field:</span>
          <select
            value={selectedFieldId}
            onChange={(e) => setSelectedFieldId(Number(e.target.value))}
            className="px-3 py-1.5 rounded-xl border border-warm-border bg-warm font-semibold"
          >
            {fields.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name} ({f.area_acres} ac · {f.district})
              </option>
            ))}
          </select>
        </div>
        {selectedField && (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="px-2.5 py-1 rounded-full bg-leaf-soft text-forest font-semibold">
              Soil: {selectedField.soil_type} · Water: {selectedField.water_availability}
            </span>
            <ProvenanceBadge type={selectedField.soil_data_source} />
          </div>
        )}
      </div>

      {/* TAB 1: FIELDS & SATELLITE */}
      {(activeSubTab === 'fields' || activeSubTab === 'satellite') && (
        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 bg-white rounded-2xl border border-warm-border p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-display font-bold text-lg flex items-center gap-2">
                <Satellite className="w-5 h-5 text-forest" /> Sentinel-2 Satellite &amp; Field Map
              </h3>
              <button onClick={loadSatellite} className="px-3 py-1.5 rounded-xl bg-leaf-soft text-forest text-xs font-bold flex items-center gap-1">
                <RefreshCw className="w-3.5 h-3.5" /> Query Sentinel-2 STAC
              </button>
            </div>
            <AgroMap
              center={[selectedField?.latitude || 12.52, selectedField?.longitude || 76.89]}
              zoom={13}
              polygonGeoJson={selectedField?.boundary_geojson}
              markers={fields.map((f) => ({ lat: f.latitude, lon: f.longitude, title: f.name, subtitle: `${f.area_acres} ac · ${f.current_crop || 'Unassigned'}` }))}
              onSelectLocation={(lat, lon) => setNewField((nf) => ({ ...nf, latitude: lat, longitude: lon }))}
            />
            <p className="text-[11px] text-gray-500">Click anywhere on the OpenStreetMap canvas to set coordinates for a new agricultural field.</p>

            {satData && (
              <div className="space-y-3 pt-2 border-t border-warm-border">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold">Available Sentinel-2 L2A Observations</span>
                  <ProvenanceBadge type={satData.data_source_type} />
                </div>
                <p className="text-[11px] bg-amber-50 border border-amber-200 text-amber-900 p-2.5 rounded-xl">
                  {satData.verification_note}
                </p>
                <div className="grid sm:grid-cols-2 gap-2.5 max-h-64 overflow-y-auto">
                  {satData.observations.map((o: any) => (
                    <div key={o.id} className="p-3 rounded-xl border border-warm-border bg-warm text-xs space-y-1">
                      <div className="font-bold text-forest truncate">{o.scene_id}</div>
                      <div>Observation Date: <strong>{new Date(o.observation_date).toLocaleDateString()}</strong></div>
                      <div>Cloud Cover: <strong>{o.cloud_cover_pct}%</strong></div>
                      <div className="text-gray-600">{o.vegetation_status}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="lg:col-span-5 bg-white rounded-2xl border border-warm-border p-5 space-y-4">
            <h3 className="font-display font-bold text-lg">Add / Map New Field</h3>
            <form onSubmit={createField} className="space-y-3 text-xs">
              <input required placeholder="Field Name (e.g. East Borewell Plot)" value={newField.name} onChange={(e) => setNewField({ ...newField, name: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-warm-border" />
              <div className="grid grid-cols-2 gap-2">
                <input type="number" step="0.1" value={newField.area_acres} onChange={(e) => setNewField({ ...newField, area_acres: Number(e.target.value) })} className="px-3 py-2 rounded-xl border border-warm-border" placeholder="Acres" />
                <select value={newField.water_availability} onChange={(e) => setNewField({ ...newField, water_availability: e.target.value })} className="px-3 py-2 rounded-xl border border-warm-border bg-white">
                  <option value="low">Low Water</option>
                  <option value="medium">Medium Water</option>
                  <option value="high">High Water</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input value={newField.district} onChange={(e) => setNewField({ ...newField, district: e.target.value })} className="px-3 py-2 rounded-xl border border-warm-border" placeholder="District" />
                <input value={newField.state} onChange={(e) => setNewField({ ...newField, state: e.target.value })} className="px-3 py-2 rounded-xl border border-warm-border" placeholder="State" />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input type="number" step="0.0001" value={newField.latitude} onChange={(e) => setNewField({ ...newField, latitude: Number(e.target.value) })} className="px-3 py-2 rounded-xl border border-warm-border" />
                <input type="number" step="0.0001" value={newField.longitude} onChange={(e) => setNewField({ ...newField, longitude: Number(e.target.value) })} className="px-3 py-2 rounded-xl border border-warm-border" />
              </div>
              <button type="submit" className="w-full py-2.5 rounded-xl bg-forest text-white font-bold">Save Field Boundary</button>
            </form>
          </div>
        </div>
      )}

      {/* TAB 2: SMART SOIL NETWORK */}
      {activeSubTab === 'soil' && (
        <div className="space-y-6">
          <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-display font-bold text-base text-amber-950">Don’t Know Your Soil NPK &amp; pH?</h3>
              <p className="text-xs text-amber-900">Book an accredited soil laboratory below with instant QR code &amp; OTP sample verification, or inspect SoilGrids modelled reference estimates.</p>
            </div>
            <div className="flex gap-2">
              <button onClick={fetchSoilGrids} className="px-3.5 py-2 rounded-xl bg-white border border-amber-300 text-xs font-bold text-amber-950">
                Check SoilGrids Reference
              </button>
              <button onClick={loadSoilData} className="px-3.5 py-2 rounded-xl bg-forest text-white text-xs font-bold">
                I Don’t Know My Soil Condition — Find Labs
              </button>
            </div>
          </div>

          {soilGridsRef && (
            <div className="bg-white rounded-2xl border border-warm-border p-4 text-xs space-y-2">
              <div className="flex justify-between items-center">
                <strong>ISRIC SoilGrids 250m Reference ({soilGridsRef.district})</strong>
                <ProvenanceBadge type={soilGridsRef.data_source_type} />
              </div>
              <p className="text-amber-800">{soilGridsRef.warning}</p>
              <div className="flex flex-wrap gap-4">
                <span>Est. pH: <strong>{soilGridsRef.estimated_ph}</strong></span>
                <span>Est. Organic Carbon: <strong>{soilGridsRef.estimated_organic_carbon_pct}%</strong></span>
                <span>Est. Total N: <strong>{soilGridsRef.estimated_total_nitrogen_cg_kg} cg/kg</strong></span>
              </div>
            </div>
          )}

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
              <h3 className="font-display font-bold text-base flex items-center gap-2"><FlaskConical className="w-4 h-4 text-forest" /> Nearby Accredited Soil Labs</h3>
              {labs.map((lab) => (
                <div key={lab.lab_id} className="p-3.5 rounded-xl border border-warm-border bg-warm flex justify-between items-center gap-3 text-xs">
                  <div>
                    <div className="font-bold text-sm text-forest">{lab.lab_name}</div>
                    <div className="text-gray-600">{lab.address} · <strong>{lab.distance_km} km</strong> away</div>
                    <div className="text-gray-500">₹{lab.charge_inr} · Turnaround {lab.turnaround_hours}h · {lab.accreditation_id}</div>
                  </div>
                  <button onClick={() => bookLab(lab.lab_id)} className="px-3 py-2 rounded-xl bg-forest text-white font-bold shrink-0">
                    Book Test
                  </button>
                </div>
              ))}
            </div>

            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
              <h3 className="font-display font-bold text-base flex items-center gap-2"><QrCode className="w-4 h-4 text-forest" /> Active Bookings &amp; QR / OTP Tracking</h3>
              {bookings.map((b) => (
                <div key={b.id} className="p-3.5 rounded-xl border border-warm-border text-xs space-y-2">
                  <div className="flex justify-between items-center">
                    <span className="font-bold text-forest">{b.booking_code} · {b.lab_name}</span>
                    <span className="px-2 py-0.5 rounded-full bg-leaf-soft text-forest font-bold">{b.status}</span>
                  </div>
                  <div className="flex items-center gap-3">
                    {(bookingQr[b.id] || b.qr_image_data) && <img src={bookingQr[b.id] || b.qr_image_data} alt="Private sample QR" className="w-16 h-16 rounded border" />}
                    <div className="space-y-1">
                      {bookingOtp[b.id] ? <div className="rounded bg-amber-50 p-2">Pickup OTP (shown only in this session): <strong className="text-sm">{bookingOtp[b.id]}</strong></div> : b.status === 'Booked' || b.status === 'Agent Assigned' ? <button onClick={() => issuePickupOtp(b.id)} className="text-forest underline font-bold">Issue a pickup OTP</button> : null}
                      <div className="text-gray-500">Sample Tag: {b.sample_tag}</div>
                      {b.assigned_agent && <div>Collection agent: {b.assigned_agent}</div>}
                      {b.qr_expires_at && <div className="text-gray-500">QR/OTP expires: {new Date(b.qr_expires_at).toLocaleString()}</div>}
                      {b.collection_location && <a className="text-forest underline" target="_blank" rel="noreferrer" href={`https://maps.google.com/?q=${b.collection_location.latitude},${b.collection_location.longitude}`}>View recorded collection location · {new Date(b.collection_location.recorded_at).toLocaleString()}</a>}
                      {b.status_history?.length > 0 && <div className="text-gray-600">Progress: {b.status_history.map((event: any) => event.status).join(' → ')}</div>}
                      {b.report_pdf_url && (
                        <button onClick={() => downloadPrivateSoilReport(b.report_id)} className="inline-block text-forest font-bold underline">Download Verified PDF Soil Report</button>
                      )}
                      {b.lab_attachment_available && <button onClick={() => downloadPrivateSoilAttachment(b.report_id)} className="text-forest font-bold underline">Download signed lab attachment</button>}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {soilEvo && soilEvo.reports.length > 0 && (
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3">
              <div className="flex justify-between items-center">
                <h3 className="font-display font-bold text-base">Soil Health Evolution ({soilEvo.field_name})</h3>
                <ProvenanceBadge type="Laboratory-Verified Data" />
              </div>
              <p className="text-xs text-emerald-800 bg-emerald-50 p-2.5 rounded-xl">{soilEvo.management_guidance}</p>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={soilEvo.reports}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="tested_at" tickFormatter={(v) => new Date(v).toLocaleDateString()} tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="nitrogen" stroke="#14452F" name="Nitrogen" strokeWidth={2} />
                    <Line type="monotone" dataKey="potassium" stroke="#D99B26" name="Potassium" strokeWidth={2} />
                    <Line type="monotone" dataKey="health_score" stroke="#2E7D32" name="Health Score" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: CROP, FERTILIZER & YIELD AI */}
      {activeSubTab === 'crops' && (
        <div className="space-y-6">
          <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-4">
            <div className="flex flex-wrap justify-between items-center gap-2">
              <h3 className="font-display font-bold text-lg flex items-center gap-2"><Sprout className="w-5 h-5 text-forest" /> Multi-Factor AI Crop, Fertilizer &amp; Yield Engine</h3>
              <ProvenanceBadge type="Model Prediction" />
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <label>N (Nitrogen)<input type="number" value={cropForm.nitrogen} onChange={(e) => setCropForm({ ...cropForm, nitrogen: Number(e.target.value) })} className="w-full mt-1 px-2.5 py-2 rounded-xl border border-warm-border" /></label>
              <label>P (Phosphorus)<input type="number" value={cropForm.phosphorus} onChange={(e) => setCropForm({ ...cropForm, phosphorus: Number(e.target.value) })} className="w-full mt-1 px-2.5 py-2 rounded-xl border border-warm-border" /></label>
              <label>K (Potassium)<input type="number" value={cropForm.potassium} onChange={(e) => setCropForm({ ...cropForm, potassium: Number(e.target.value) })} className="w-full mt-1 px-2.5 py-2 rounded-xl border border-warm-border" /></label>
              <label>Soil pH<input type="number" step="0.1" value={cropForm.ph} onChange={(e) => setCropForm({ ...cropForm, ph: Number(e.target.value) })} className="w-full mt-1 px-2.5 py-2 rounded-xl border border-warm-border" /></label>
            </div>
            <div className="flex flex-wrap gap-2">
              <button onClick={runCropAi} className="px-4 py-2 rounded-xl bg-forest text-white text-xs font-bold">Run Crop Recommendation ML</button>
              <button onClick={runFertAi} className="px-4 py-2 rounded-xl bg-leaf text-white text-xs font-bold">Get Fertilizer &amp; Organic Guidance</button>
              <button onClick={runYieldAi} className="px-4 py-2 rounded-xl bg-gold text-charcoal text-xs font-bold">Predict Yield, Rotation &amp; Harvest</button>
            </div>

            {cropRec && (
              <div className="space-y-3 pt-3 border-t border-warm-border">
                <div className="text-xs font-bold text-forest">Top 5 Recommended Crops ({cropRec.model_name})</div>
                <div className="grid md:grid-cols-5 gap-3">
                  {cropRec.top_recommendations.map((c: any) => (
                    <div key={c.crop} className="p-3 rounded-xl border border-warm-border bg-warm text-xs space-y-1">
                      <div className="font-display font-bold text-sm text-forest">{c.crop}</div>
                      <div>Suitability: <strong>{c.suitability_score}%</strong></div>
                      <div>ML Conf: <strong>{c.model_confidence_pct}%</strong></div>
                      <div>Yield: {c.expected_yield_quintals} qtl</div>
                      <div className="font-semibold text-emerald-800">Est. Profit: ₹{c.estimated_profit_inr.toLocaleString('en-IN')}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="grid md:grid-cols-2 gap-4">
              {fertRec && (
                <div className="p-4 rounded-xl bg-emerald-50/70 border border-emerald-200 text-xs space-y-2">
                  <div className="font-bold text-sm text-forest">Fertilizer Recommendation: {fertRec.recommended_fertilizer} ({fertRec.confidence_pct}%)</div>
                  <div><strong>Deficiencies:</strong> {fertRec.deficiencies.join('; ')}</div>
                  <div><strong>Organic Alternatives:</strong> {fertRec.organic_alternatives[0]}</div>
                  <div><strong>Timing:</strong> {fertRec.application_timing}</div>
                  <div className="text-amber-900"><strong>Precautions:</strong> {fertRec.precautions}</div>
                </div>
              )}

              {yieldRes && (
                <div className="p-4 rounded-xl bg-warm border border-warm-border text-xs space-y-2">
                  <div className="font-bold text-sm text-forest">Yield Forecast ({yieldRes.model_name}): {yieldRes.total_estimated_production_quintals} qtl</div>
                  <div>Per Acre: <strong>{yieldRes.estimated_yield_quintal_per_acre} qtl/acre</strong> (±{yieldRes.prediction_uncertainty_pct}%)</div>
                  <div>Range: {yieldRes.confidence_range_quintals[0]} – {yieldRes.confidence_range_quintals[1]} qtl</div>
                  {harvestPred && <div>Harvest Window: <strong>{harvestPred.estimated_harvest_window.join(' to ')}</strong> ({harvestPred.days_remaining} days left)</div>}
                  {rotationRes && (
                    <div>
                      <strong>3-Season Rotation:</strong> {rotationRes.three_season_plan.map((s: any) => `${s.season}: ${s.crop}`).join(' → ')}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: DISEASE CNN + GRAD-CAM & PEST OUTBREAKS */}
      {activeSubTab === 'disease' && (
        <div className="grid lg:grid-cols-2 gap-6">
          <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="font-display font-bold text-base">AI Leaf Disease Detection (Grad-CAM)</h3>
              <ProvenanceBadge type="Model Prediction" />
            </div>
            <label className="flex items-center justify-center gap-2 border-2 border-dashed border-forest/30 rounded-xl p-5 cursor-pointer hover:bg-leaf-soft/30 text-xs font-bold text-forest">
              <Upload className="w-4 h-4" /> Upload Crop Leaf Image (.jpg / .png)
              <input type="file" accept="image/*" className="hidden" onChange={(e) => e.target.files?.[0] && uploadDiseaseLeaf(e.target.files[0])} />
            </label>
            {diseaseRes && (
              <div className="space-y-3 text-xs border-t border-warm-border pt-3">
                <div className="flex justify-between items-center">
                  <div>
                    <div className="font-bold text-base text-forest">{diseaseRes.disease_name}</div>
                    <div>Crop: {diseaseRes.crop_name} · Confidence: <strong>{diseaseRes.confidence_pct}%</strong></div>
                  </div>
                  <span className="px-2.5 py-1 rounded-full bg-amber-100 text-amber-900 font-bold">
                    Attention Area: {diseaseRes.indicative_attention_area_pct}%
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <img src={diseaseRes.uploaded_image_url} alt="Uploaded leaf" className="rounded-xl border h-36 w-full object-cover" />
                  <img src={diseaseRes.heatmap_url} alt="Grad-CAM heatmap" className="rounded-xl border h-36 w-full object-cover" />
                </div>
                <p className="text-[11px] bg-amber-50 text-amber-900 p-2 rounded-lg">{diseaseRes.severity_disclaimer}</p>
                <div><strong>Preventive Measures:</strong> {diseaseRes.preventive_measures.join(' · ')}</div>
              </div>
            )}
            {diseaseHist.length > 0 && (
              <div className="text-xs space-y-1.5 pt-2 border-t border-warm-border">
                <div className="font-bold">Recent Detections</div>
                {diseaseHist.slice(0, 4).map((h) => (
                  <div key={h.id} className="flex justify-between text-gray-600">
                    <span>{h.disease_name}</span>
                    <span>{h.confidence_pct}%</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-4">
            <div className="flex justify-between items-center">
              <h3 className="font-display font-bold text-base flex items-center gap-2"><Bug className="w-4 h-4 text-forest" /> Pest Detection &amp; Outbreak Map</h3>
              <ProvenanceBadge type="User-Submitted Data" />
            </div>
            <label className="flex items-center justify-center gap-2 border-2 border-dashed border-amber-400/50 rounded-xl p-4 cursor-pointer hover:bg-amber-50 text-xs font-bold text-amber-900">
              <Upload className="w-4 h-4" /> Identify Pest from Photo (12-Class Pest CNN)
              <input type="file" accept="image/*" className="hidden" onChange={(e) => e.target.files?.[0] && uploadPestImage(e.target.files[0])} />
            </label>
            {pestRes && (
              <div className="p-3 rounded-xl bg-amber-50 text-xs space-y-1">
                <div className="font-bold text-sm">{pestRes.pest_name} ({pestRes.confidence_pct}%) — Risk: {pestRes.risk_indicator}</div>
                <div>{pestRes.preventive_guidance}</div>
              </div>
            )}
            <form onSubmit={submitPestReport} className="grid grid-cols-3 gap-2 text-xs">
              <input value={pestForm.crop_name} onChange={(e) => setPestForm({ ...pestForm, crop_name: e.target.value })} placeholder="Crop" className="px-2.5 py-2 rounded-xl border border-warm-border" />
              <input value={pestForm.pest_name} onChange={(e) => setPestForm({ ...pestForm, pest_name: e.target.value })} placeholder="Pest" className="px-2.5 py-2 rounded-xl border border-warm-border" />
              <button type="submit" className="px-3 py-2 rounded-xl bg-forest text-white font-bold">Report Sighting</button>
            </form>
            {outbreakMap && (
              <div className="space-y-2">
                <AgroMap
                  center={[selectedField?.latitude || 13.08, selectedField?.longitude || 77.58]}
                  zoom={8}
                  heightClass="h-48"
                  markers={outbreakMap.reports.map((r: any) => ({
                    lat: r.latitude,
                    lon: r.longitude,
                    title: `${r.pest_name} on ${r.crop_name} (${r.verification_status})`,
                    subtitle: `${r.district} · ${r.description}`,
                    color: r.verification_status === 'Expert Verified' ? '#14452F' : '#D99B26',
                  }))}
                />
                <p className="text-[11px] text-gray-500">{outbreakMap.disclaimer}</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 5: WEATHER, IRRIGATION & WATER BUDGET */}
      {activeSubTab === 'weather' && (
        <div className="space-y-6">
          {weather && (
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-4">
              <div className="flex flex-wrap justify-between items-center gap-2">
                <h3 className="font-display font-bold text-lg flex items-center gap-2"><CloudRain className="w-5 h-5 text-forest" /> Weather &amp; Crop Advisor — {weather.district}</h3>
                <ProvenanceBadge type={weather.data_source_type} timestamp={weather.fetched_at} />
              </div>
              {weather.error && <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-950">{weather.error}</div>}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-warm">Temp: <strong className="text-base block">{weather.current.temperature_c == null ? 'Unavailable' : `${weather.current.temperature_c}°C`}</strong></div>
                <div className="p-3 rounded-xl bg-warm">Humidity: <strong className="text-base block">{weather.current.humidity_pct == null ? 'Unavailable' : `${weather.current.humidity_pct}%`}</strong></div>
                <div className="p-3 rounded-xl bg-warm">Rain Now: <strong className="text-base block">{weather.current.rainfall_mm == null ? 'Unavailable' : `${weather.current.rainfall_mm} mm`}</strong></div>
                <div className="p-3 rounded-xl bg-warm">Wind: <strong className="text-base block">{weather.current.wind_speed_kmh == null ? 'Unavailable' : `${weather.current.wind_speed_kmh} km/h`}</strong></div>
              </div>
              <div className="grid md:grid-cols-2 gap-3 text-xs">
                {weather.advisories.map((a: any) => (
                  <div key={a.title} className="p-3 rounded-xl border border-amber-200 bg-amber-50/60">
                    <div className="font-bold text-amber-950">{a.title}</div>
                    <div className="text-amber-900 mt-0.5">{a.advice}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3 text-xs">
              <div className="flex justify-between items-center">
                <h3 className="font-display font-bold text-base flex items-center gap-2"><Droplets className="w-4 h-4 text-forest" /> Smart Irrigation &amp; Water Budget Simulator</h3>
                <button onClick={runIrrigation} className="px-3 py-1.5 rounded-xl bg-forest text-white font-bold">Compute Field Schedule</button>
              </div>
              {irrigPlan && (
                <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 space-y-1">
                  <div className="font-bold text-forest">Recommended: {irrigPlan.schedule.recommended_liters_per_day.toLocaleString()} L/day ({irrigPlan.schedule.net_irrigation_mm_day} mm/day)</div>
                  <div>ET0: {irrigPlan.schedule.et0_mm_day} mm · Kc: {irrigPlan.schedule.crop_kc} · Efficiency: {irrigPlan.schedule.efficiency_factor * 100}%</div>
                  <div>{irrigPlan.schedule.frequency_note}</div>
                </div>
              )}
              <div className="pt-2 border-t border-warm-border space-y-2">
                <label className="font-bold block">Available Water Quantity (Liters for season)</label>
                <div className="flex gap-2">
                  <input type="number" value={availWaterLiters} onChange={(e) => setAvailWaterLiters(Number(e.target.value))} className="flex-1 px-3 py-2 rounded-xl border border-warm-border" />
                  <button onClick={runWaterBudget} className="px-4 py-2 rounded-xl bg-gold text-charcoal font-bold">Simulate Feasible Crops</button>
                </div>
                {waterBudgetRes && (
                  <div className="space-y-1.5 pt-2">
                    <div className="font-semibold">Effective Seasonal Depth: {waterBudgetRes.effective_water_depth_mm} mm</div>
                    <div className="flex flex-wrap gap-1.5">
                      {waterBudgetRes.feasible_crops.map((c: any) => (
                        <span key={c.crop} className="px-2.5 py-1 rounded-full bg-leaf-soft text-forest font-semibold">
                          {c.crop} ({c.water_coverage_pct}% fit)
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3 text-xs">
              <h3 className="font-display font-bold text-base">ESP32 / Arduino IoT Hardware Telemetry</h3>
              <p className="text-gray-600">{iotData?.note || 'Connect ESP32/Arduino moisture probes to /api/irrigation/iot-telemetry.'}</p>
              {iotData?.readings?.length ? (
                <div className="space-y-2">
                  {iotData.readings.slice(0, 4).map((r: any, idx: number) => (
                    <div key={idx} className="p-2.5 rounded-xl bg-warm border border-warm-border flex justify-between">
                      <span><strong>{r.device_id}</strong> ({r.device_type})</span>
                      <span>Moisture: {r.soil_moisture_pct}% · Temp: {r.temperature_c}°C</span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="p-4 rounded-xl bg-warm border border-warm-border text-gray-500">
                  No physical IoT sensors currently transmitting for this field. (No fabricated readings displayed.)
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 6: FINANCE, PROFIT SIMULATOR & EXPENSES */}
      {activeSubTab === 'finance' && (
        <div className="space-y-6">
          {simRes && (
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-4">
              <div className="flex justify-between items-center">
                <h3 className="font-display font-bold text-lg flex items-center gap-2"><IndianRupee className="w-5 h-5 text-forest" /> Crop Profit &amp; Cost Comparison Simulator ({simRes.area_acres} Acres)</h3>
                <ProvenanceBadge type={simRes.data_source_type} />
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={simRes.comparisons.map((c: any) => ({
                    crop: c.crop,
                    Low: c.scenarios.low.net_profit_inr,
                    Expected: c.scenarios.expected.net_profit_inr,
                    High: c.scenarios.high.net_profit_inr,
                  }))}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="crop" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="Low" fill="#D99B26" />
                    <Bar dataKey="Expected" fill="#14452F" />
                    <Bar dataKey="High" fill="#4CAF50" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                {simRes.comparisons.map((c: any) => (
                  <div key={c.crop} className="p-3 rounded-xl border border-warm-border bg-warm space-y-1">
                    <div className="font-bold text-sm text-forest">{c.crop}</div>
                    <div>Total Est. Cost: ₹{c.total_cost_inr.toLocaleString('en-IN')}</div>
                    <div>Break-Even: ₹{c.break_even_price_per_quintal}/qtl</div>
                    <div className="font-bold text-emerald-800">Expected Net: ₹{c.scenarios.expected.net_profit_inr.toLocaleString('en-IN')}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3 text-xs">
              <h3 className="font-display font-bold text-base">Record Farming Expense (Works Offline)</h3>
              <form onSubmit={addExpense} className="space-y-2.5">
                <div className="grid grid-cols-3 gap-2">
                  <input value={expForm.crop_name} onChange={(e) => setExpForm({ ...expForm, crop_name: e.target.value })} placeholder="Crop" className="px-2.5 py-2 rounded-xl border border-warm-border" />
                  <select value={expForm.category} onChange={(e) => setExpForm({ ...expForm, category: e.target.value })} className="px-2.5 py-2 rounded-xl border border-warm-border bg-white">
                    <option value="seeds">Seeds</option>
                    <option value="fertilizer">Fertilizer</option>
                    <option value="labour">Labour</option>
                    <option value="irrigation">Irrigation</option>
                    <option value="machinery">Machinery</option>
                    <option value="pesticide">Pesticide</option>
                    <option value="transport">Transport</option>
                  </select>
                  <input type="number" value={expForm.amount_inr} onChange={(e) => setExpForm({ ...expForm, amount_inr: Number(e.target.value) })} placeholder="Amount ₹" className="px-2.5 py-2 rounded-xl border border-warm-border" />
                </div>
                <input value={expForm.notes} onChange={(e) => setExpForm({ ...expForm, notes: e.target.value })} placeholder="Notes (optional)" className="w-full px-3 py-2 rounded-xl border border-warm-border" />
                <button type="submit" className="w-full py-2.5 rounded-xl bg-forest text-white font-bold">Save Expense</button>
              </form>
            </div>

            {expSummary && (
              <div className="bg-white rounded-2xl border border-warm-border p-5 space-y-3 text-xs">
                <div className="flex justify-between items-center">
                  <h3 className="font-display font-bold text-base">Expense &amp; Profit Ledger</h3>
                  <ProvenanceBadge type={expSummary.data_source_type} />
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <div className="p-2.5 rounded-xl bg-warm">Total Expense<strong className="block text-sm">₹{expSummary.total_expense_inr.toLocaleString('en-IN')}</strong></div>
                  <div className="p-2.5 rounded-xl bg-warm">Revenue<strong className="block text-sm">₹{expSummary.total_recorded_revenue_inr.toLocaleString('en-IN')}</strong></div>
                  <div className="p-2.5 rounded-xl bg-emerald-50 text-forest">Net Profit<strong className="block text-sm">₹{expSummary.net_recorded_profit_inr.toLocaleString('en-IN')}</strong></div>
                </div>
                <div className="max-h-36 overflow-y-auto space-y-1">
                  {expSummary.entries.map((e: any) => (
                    <div key={e.id} className="flex justify-between border-b border-warm-border py-1">
                      <span>{e.crop_name} · {e.category}</span>
                      <strong>₹{e.amount_inr.toLocaleString('en-IN')}</strong>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  ))}</LocalizedView>;
};
