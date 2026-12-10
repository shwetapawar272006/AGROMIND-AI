import React, { useState } from 'react';
import { LocalizedView } from '../context/LanguageContext';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Sprout, FlaskConical, Satellite, TrendingUp, ShoppingBag, Truck,
  Bot, ShieldCheck, ArrowRight, CheckCircle2, CloudRain, Bug,
  MapPin, Sparkles, Database, Cpu, Globe
} from 'lucide-react';
import { LanguageSelect } from '../components/LanguageSelect';

const fadeUp = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.45 } },
};

export const LandingPage: React.FC = () => {
  const [previewBudget, setPreviewBudget] = useState(40000);
  const [previewWater, setPreviewWater] = useState<'low' | 'medium' | 'high'>('low');

  const previewCrop =
    previewWater === 'low' && previewBudget <= 45000
      ? { crop: 'Groundnut (TMV-2)', water: '450 mm', cost: '₹37,000 (2 ac)', rev: '₹1,22,040 est.', reason: 'High drought resilience, legume N-fixation, strong Karnataka/Maharashtra mandi demand.' }
      : previewWater === 'medium'
      ? { crop: 'Maize (Hybrid)', water: '500 mm', cost: '₹33,000 (2 ac)', rev: '₹89,000 est.', reason: 'Balanced seasonal moisture fit, fast 100-day turnaround, feed processor demand.' }
      : { crop: 'Rice / Banana', water: '1,200 mm', cost: '₹44,000 (2 ac)', rev: '₹1,03,400 est.', reason: 'Suitable only with assured canal/borewell irrigation supply.' };

  return <LocalizedView>{((
    <div className="min-h-screen bg-[#FAF9F5] text-[#1C2420]">
      {/* Navbar */}
      <header className="sticky top-0 z-40 bg-[#FAF9F5]/95 backdrop-blur border-b border-warm-border">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-forest flex items-center justify-center text-white shadow-sm">
              <Sprout className="w-5 h-5 text-leaf-bright" />
            </div>
            <div>
              <span className="font-display font-bold text-lg text-forest tracking-tight">AgroMind AI</span>
              <span className="hidden md:inline-block ml-2 text-xs font-medium text-emerald-700 bg-leaf-soft px-2 py-0.5 rounded-full">
                From Soil to Sale
              </span>
            </div>
          </div>
          <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-charcoal/80">
            <a href="#problem" className="hover:text-forest transition">Why AgroMind</a>
            <a href="#how-it-works" className="hover:text-forest transition">How It Works</a>
            <a href="#modules" className="hover:text-forest transition">AI Modules</a>
            <a href="#marketplace" className="hover:text-forest transition">Marketplace</a>
          </nav>
          <div className="flex items-center gap-3">
            <LanguageSelect />
            <Link to="/auth" className="text-sm font-semibold text-forest hover:underline">
              Sign In
            </Link>
            <Link
              to="/auth?mode=demo"
              className="px-4 py-2 rounded-xl bg-forest text-white text-sm font-semibold hover:bg-forest-light transition shadow-sm flex items-center gap-1.5"
            >
              Launch Demo <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </header>

      {/* 1. Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-br from-[#0E3322] via-[#14452F] to-[#1D5C3F] text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-16 lg:py-24 grid lg:grid-cols-12 gap-10 items-center">
          <motion.div initial="hidden" animate="visible" variants={fadeUp} className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/20 text-xs font-semibold text-amber-300">
              <Sparkles className="w-3.5 h-3.5" />
              Built for Indian Farmers · 4 Languages · Offline-Ready PWA
            </div>
            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl font-extrabold leading-tight tracking-tight">
              From Soil to Sale — <span className="text-amber-300">Intelligence</span> for Every Acre.
            </h1>
            <p className="text-base sm:text-lg text-emerald-100/90 max-w-2xl leading-relaxed">
              AgroMind AI connects Indian farmers with accredited soil labs, Sentinel-2 satellite monitoring,
              real-data ML crop &amp; yield engines, leaf disease Grad-CAM diagnostics, live mandi intelligence,
              direct B2B buyers, and smart logistics — all inside one unified ecosystem.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Link
                to="/auth?mode=demo"
                className="px-6 py-3.5 rounded-xl bg-gold text-[#1C2420] font-bold text-sm hover:bg-amber-400 transition shadow-lg flex items-center gap-2"
              >
                Explore Live Platform (Demo Accounts) <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/auth?mode=register"
                className="px-6 py-3.5 rounded-xl bg-white/10 border border-white/25 text-white font-semibold text-sm hover:bg-white/20 transition"
              >
                Register Farm / Lab / Buyer
              </Link>
            </div>
          </motion.div>

          {/* Interactive Hero Decision Preview */}
          <motion.div initial="hidden" animate="visible" variants={fadeUp} className="lg:col-span-5 bg-white text-[#1C2420] rounded-2xl p-6 shadow-2xl border border-emerald-900/10">
            <div className="flex items-center justify-between mb-4">
              <span className="text-xs font-bold uppercase tracking-wider text-forest bg-leaf-soft px-2.5 py-1 rounded-full">
                Central Decision Engine Preview
              </span>
              <span className="text-[11px] text-gray-500">2 Acres · Explainable AI</span>
            </div>
            <p className="text-sm font-medium text-gray-700 bg-warm p-3 rounded-xl border border-warm-border mb-4">
              “I own two acres of land. I have <strong>{previewWater}</strong> water and a budget of{' '}
              <strong>₹{previewBudget.toLocaleString('en-IN')}</strong>. What should I grow?”
            </p>
            <div className="grid grid-cols-2 gap-3 mb-4 text-xs">
              <div>
                <label className="font-semibold text-gray-600 block mb-1">Water Availability</label>
                <div className="flex gap-1">
                  {(['low', 'medium', 'high'] as const).map((w) => (
                    <button
                      key={w}
                      onClick={() => setPreviewWater(w)}
                      className={`flex-1 py-1.5 rounded-lg capitalize font-semibold border ${
                        previewWater === w ? 'bg-forest text-white border-forest' : 'bg-gray-50 text-gray-700 border-gray-200'
                      }`}
                    >
                      {w}
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <label className="font-semibold text-gray-600 block mb-1">Budget (₹)</label>
                <input
                  type="range"
                  min={25000}
                  max={80000}
                  step={5000}
                  value={previewBudget}
                  onChange={(e) => setPreviewBudget(Number(e.target.value))}
                  className="w-full accent-[#14452F]"
                />
              </div>
            </div>
            <div className="rounded-xl bg-emerald-50/80 border border-emerald-200 p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-emerald-800">RECOMMENDED CROP</span>
                <span className="text-xs font-bold text-amber-700 bg-amber-100 px-2 py-0.5 rounded-full">
                  Not Guaranteed (Planning Est.)
                </span>
              </div>
              <div className="text-xl font-display font-bold text-forest">{previewCrop.crop}</div>
              <p className="text-xs text-gray-700">{previewCrop.reason}</p>
              <div className="grid grid-cols-3 gap-2 pt-2 border-t border-emerald-200/70 text-xs">
                <div><span className="text-gray-500 block">Water</span><strong>{previewCrop.water}</strong></div>
                <div><span className="text-gray-500 block">Est. Cost</span><strong>{previewCrop.cost}</strong></div>
                <div><span className="text-gray-500 block">Est. Rev</span><strong>{previewCrop.rev}</strong></div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* 2 & 3. Problem Statement + Intro */}
      <section id="problem" className="max-w-7xl mx-auto px-4 sm:px-6 py-16">
        <div className="grid lg:grid-cols-2 gap-10 items-center">
          <div className="space-y-4">
            <span className="text-xs font-bold uppercase tracking-wider text-leaf">The Challenge</span>
            <h2 className="font-display text-3xl font-bold text-charcoal">
              Farming decisions fail when soil, weather, and market data live in silos.
            </h2>
            <p className="text-gray-600 leading-relaxed">
              Indian farmers often sow without soil nutrient tests, over-irrigate or face sudden drought stress,
              discover leaf blights too late, and sell at opaque local mandis without knowing regional buyer demand or transport costs.
            </p>
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            {[
              { title: 'Zero Soil Guesswork', desc: 'QR+OTP soil lab bookings auto-update crop and fertilizer AI models.', icon: FlaskConical },
              { title: 'Real-Data ML & Satellites', desc: 'Trained on real agricultural archives + live Open-Meteo & Sentinel-2 STAC.', icon: Satellite },
              { title: 'Direct B2B Procurement', desc: 'Intelligent buyer matching, reverse auctions, and 3-farmer group selling.', icon: ShoppingBag },
              { title: 'Honest Provenance', desc: 'Every screen separates Live API, Lab-Verified, Historical, and Model data.', icon: ShieldCheck },
            ].map((card) => (
              <div key={card.title} className="bg-white p-5 rounded-2xl border border-warm-border shadow-sm">
                <card.icon className="w-6 h-6 text-forest mb-2.5" />
                <h3 className="font-display font-bold text-base mb-1">{card.title}</h3>
                <p className="text-xs text-gray-600 leading-relaxed">{card.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 4. How It Works */}
      <section id="how-it-works" className="bg-white border-y border-warm-border py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <span className="text-xs font-bold uppercase tracking-wider text-leaf">Connected Journey</span>
            <h2 className="font-display text-3xl font-bold mt-1">From Soil to Sale in One Ecosystem</h2>
          </div>
          <div className="grid md:grid-cols-5 gap-4">
            {[
              { step: '01', title: 'Map & Test Soil', desc: 'Draw farm polygon on Leaflet & book nearby lab with QR + OTP.' },
              { step: '02', title: 'AI Crop & Budget Plan', desc: 'Combine NPK, water limits, budget & yield ML for explainable plans.' },
              { step: '03', title: 'Monitor & Protect', desc: 'Track Sentinel-2 scenes, weather advisories, Grad-CAM disease & pests.' },
              { step: '04', title: 'Forecast & Match Buyers', desc: 'Compare AGMARKNET mandis, launch reverse auctions or group pools.' },
              { step: '05', title: 'Ship & Track Profit', desc: 'Optimize transport & cold storage, issue QR traceability, log net profit.' },
            ].map((s) => (
              <div key={s.step} className="p-5 rounded-2xl bg-[#FAF9F5] border border-warm-border">
                <div className="text-xs font-bold text-gold mb-2">STEP {s.step}</div>
                <h3 className="font-display font-bold text-base mb-1.5 text-forest">{s.title}</h3>
                <p className="text-xs text-gray-600 leading-relaxed">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 5-10. Feature Demonstrations & Previews */}
      <section id="modules" className="max-w-7xl mx-auto px-4 sm:px-6 py-16 space-y-10">
        <div className="text-center max-w-2xl mx-auto">
          <span className="text-xs font-bold uppercase tracking-wider text-leaf">14 Core + 13 Extended Modules</span>
          <h2 className="font-display text-3xl font-bold mt-1">Production-Grade AgriTech Capabilities</h2>
        </div>

        <div className="grid md:grid-cols-3 gap-6">
          {[
            {
              icon: Cpu,
              badge: 'Module 1 & 9',
              title: 'Multi-Factor Crop & Yield AI',
              desc: 'Compares XGBoost, Random Forest, Decision Tree, and SVM across 22 crops, plus chronological India district yield regression with uncertainty bounds.',
            },
            {
              icon: FlaskConical,
              badge: 'Module 2 & 8',
              title: 'Smart Soil Lab Network (QR + OTP)',
              desc: 'Lab discovery by distance, QR sample tags, OTP verification, auto-generated ReportLab PDF reports, and multi-season Soil Health Evolution.',
            },
            {
              icon: Satellite,
              badge: 'Module 3 & 6',
              title: 'Sentinel-2 STAC & Weather Advisor',
              desc: 'Queries live Element84 Sentinel-2 L2A scenes with real acquisition dates & cloud cover %, paired with Open-Meteo 7-day crop advisories.',
            },
            {
              icon: Bug,
              badge: 'Module 4 & 5',
              title: 'Grad-CAM Disease & Pest Outbreaks',
              desc: 'MobileNetV2 trained on PlantDoc field leaves with Grad-CAM heatmaps + 12-class pest CNN + spatial 25km community outbreak clustering.',
            },
            {
              icon: CloudRain,
              badge: 'Module 7 & 10',
              title: 'Water Budget & Profit Simulator',
              desc: 'FAO-56 ET0 irrigation scheduling, water budget simulator, ESP32/Arduino telemetry ingestion, and Low/Expected/High profit scenarios.',
            },
            {
              icon: Bot,
              badge: 'Module 14 + PWA',
              title: 'Multilingual Voice AI + Offline Mode',
              desc: 'Speaks English, Hindi, Kannada, and Marathi with RAG citations, consent-governed Personal Farming Memory, and offline PWA sync.',
            },
          ].map((m) => (
            <div key={m.title} className="bg-white rounded-2xl p-6 border border-warm-border shadow-sm hover:shadow-md transition">
              <div className="flex items-center justify-between mb-3">
                <div className="w-10 h-10 rounded-xl bg-leaf-soft flex items-center justify-center text-forest">
                  <m.icon className="w-5 h-5" />
                </div>
                <span className="text-[11px] font-bold text-emerald-800 bg-emerald-50 px-2.5 py-0.5 rounded-full">
                  {m.badge}
                </span>
              </div>
              <h3 className="font-display font-bold text-lg mb-2">{m.title}</h3>
              <p className="text-sm text-gray-600 leading-relaxed">{m.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 9. Marketplace Preview */}
      <section id="marketplace" className="bg-forest text-white py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 grid lg:grid-cols-2 gap-10 items-center">
          <div className="space-y-4">
            <span className="text-xs font-bold uppercase tracking-wider text-amber-300">Modules 11, 12 &amp; 13</span>
            <h2 className="font-display text-3xl font-bold">Mandi Intelligence, Reverse Auctions &amp; Group Selling</h2>
            <p className="text-emerald-100/90 text-sm leading-relaxed">
              Smallholder farmers can pool harvests (e.g., three farmers combining 300 kg each into a 900 kg wholesale lot),
              receive ranked buyer matches with clear scoring reasons, run live WebSocket reverse auctions, optimize
              pickup transport &amp; cold storage, and issue QR crop traceability certificates.
            </p>
            <div className="flex flex-wrap gap-4 pt-2 text-xs">
              <span className="flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-amber-300" /> 1.27M+ Historical AGMARKNET Rows</span>
              <span className="flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-amber-300" /> Live WebSocket Reverse Auctions</span>
              <span className="flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-amber-300" /> QR Batch Traceability</span>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4 text-[#1C2420]">
            {[
              { icon: TrendingUp, title: 'AI Price Forecast', val: 'Chronological Holdout', sub: 'Separated from live mandi prices' },
              { icon: ShoppingBag, title: 'Group Selling Pools', val: '3 Farmers → 900 kg', sub: 'Consent & quantity tracked' },
              { icon: Truck, title: 'Logistics Optimizer', val: 'Cost + Cold-Chain', sub: 'Ranked by distance & capacity' },
              { icon: MapPin, title: 'Cold Storage Finder', val: 'Live Tonnage Slots', sub: 'Direct reservation requests' },
            ].map((b) => (
              <div key={b.title} className="bg-white rounded-2xl p-4 shadow-lg">
                <b.icon className="w-5 h-5 text-forest mb-2" />
                <div className="text-xs text-gray-500">{b.title}</div>
                <div className="font-display font-bold text-base text-forest">{b.val}</div>
                <div className="text-[11px] text-gray-600 mt-1">{b.sub}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 11. Platform Data & Architecture Scale */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 py-14">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-6 text-center">
          {[
            { num: '12', label: 'Verified Public Datasets Acquired' },
            { num: '1.27M+', label: 'Clean AGMARKNET Price Records' },
            { num: '8', label: 'Trained ML & CNN Models' },
            { num: '6', label: 'Role-Based Live Dashboards' },
          ].map((stat) => (
            <div key={stat.label} className="bg-white rounded-2xl p-6 border border-warm-border shadow-sm">
              <div className="font-display text-3xl font-extrabold text-forest">{stat.num}</div>
              <div className="text-xs text-gray-600 mt-1 font-medium">{stat.label}</div>
            </div>
          ))}
        </div>
      </section>

      {/* 12. Testimonials (Clearly Labelled as Demo Content) */}
      <section className="bg-warm-border/30 py-14 border-y border-warm-border">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-8">
            <div>
              <h2 className="font-display text-2xl font-bold">Stakeholder Experience Highlights</h2>
              <p className="text-xs text-gray-600">Illustrative user scenarios from our seeded demonstration environment.</p>
            </div>
            <span className="px-3 py-1 rounded-full bg-amber-100 text-amber-900 border border-amber-300 text-xs font-bold">
              DEMO CONTENT — ILLUSTRATIVE TESTIMONIALS
            </span>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            {[
              {
                quote: '“Booking a nearby Mandya soil lab via QR & OTP automatically updated my 2-acre Groundnut plan to match my ₹40,000 budget and low borewell water.”',
                who: 'Ramesh Gowda · Demo Farmer (Mandya, Karnataka)',
              },
              {
                quote: '“Pooling 300 kg of onions each with two neighboring farmers gave us a 900 kg Grade-A batch that attracted supermarket buyers directly.”',
                who: 'Suresh Patil · Demo Farmer (Nashik, Maharashtra)',
              },
              {
                quote: '“Scanning the QR batch code and seeing lab soil context, harvest date, and cold-chain transit logs simplifies supermarket procurement.”',
                who: 'FreshHarvest Procurement · Demo Buyer (Bengaluru)',
              },
            ].map((t) => (
              <div key={t.who} className="bg-white rounded-2xl p-6 border border-warm-border shadow-sm">
                <span className="inline-block text-[10px] font-bold uppercase tracking-wider text-amber-800 bg-amber-50 px-2 py-0.5 rounded mb-3">
                  Demo Testimonial
                </span>
                <p className="text-sm text-gray-700 italic leading-relaxed mb-4">{t.quote}</p>
                <div className="text-xs font-bold text-forest">{t.who}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 13. Call to Action */}
      <section className="max-w-5xl mx-auto px-4 sm:px-6 py-16 text-center space-y-5">
        <h2 className="font-display text-3xl sm:text-4xl font-extrabold text-forest">
          Ready to Test the Complete Farmer-to-Buyer Journey?
        </h2>
        <p className="text-gray-600 max-w-2xl mx-auto text-sm sm:text-base">
          Log in immediately using any of our 25 seeded demo accounts across Farmers, Soil Labs, Buyers, Transport Providers, Experts, and Admins.
        </p>
        <div className="flex justify-center gap-4 pt-2">
          <Link
            to="/auth?mode=demo"
            className="px-7 py-3.5 rounded-xl bg-forest text-white font-bold text-sm hover:bg-forest-light transition shadow-md"
          >
            Open Interactive Demo Portal
          </Link>
        </div>
      </section>

      {/* 14. Footer */}
      <footer className="bg-[#1C2420] text-gray-300 py-10 text-xs">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Sprout className="w-4 h-4 text-leaf-bright" />
            <span className="font-display font-bold text-white">AgroMind AI</span>
            <span className="text-gray-400">· “From Soil to Sale – Empowering Every Farmer with Intelligence.”</span>
          </div>
          <div className="flex items-center gap-4 text-gray-400">
            <span className="flex items-center gap-1"><Database className="w-3.5 h-3.5" /> Open Agri Datasets</span>
            <span className="flex items-center gap-1"><Globe className="w-3.5 h-3.5" /> EN / HI / KN / MR</span>
          </div>
        </div>
      </footer>
    </div>
  ))}</LocalizedView>;
};
