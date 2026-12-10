import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Sprout, ArrowLeft, LogIn, UserPlus, Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../services/api';
import { LanguageSelect } from '../components/LanguageSelect';
import { LocalizedView, translateCurrent, useLanguage } from '../context/LanguageContext';

interface DemoAccount {
  id: number;
  email: string;
  full_name: string;
  role: string;
  district: string;
  state: string;
}

export const AuthPage: React.FC = () => {
  const [params] = useSearchParams();
  const initialMode = params.get('mode') === 'register' ? 'register' : 'login';
  const [mode, setMode] = useState<'login' | 'register'>(initialMode);
  const [email, setEmail] = useState('farmer1@agromind.in');
  const [password, setPassword] = useState('AgroDemo@2026');
  const [fullName, setFullName] = useState('');
  const [role, setRole] = useState('farmer');
  const [district, setDistrict] = useState('Mandya');
  const [stateName, setStateName] = useState('Karnataka');
  const { language } = useLanguage();
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState<DemoAccount[]>([]);

  const { login, register } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    apiRequest<{ accounts: DemoAccount[] }>('/api/auth/demo-accounts')
      .then((res) => setDemoAccounts(res.accounts || []))
      .catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const user =
        mode === 'login'
          ? await login(email, password)
          : await register({
              email,
              password,
              full_name: fullName,
              role,
              district,
              state: stateName,
              preferred_language: language,
              location_consent: true,
              memory_consent: true,
            });
      navigate(`/dashboard/${user.role}`);
    } catch (err: any) {
      setError(translateCurrent(err.message || 'Authentication failed'));
    } finally {
      setSubmitting(false);
    }
  };

  const quickDemoLogin = async (accEmail: string) => {
    setError('');
    setSubmitting(true);
    try {
      const user = await login(accEmail, 'AgroDemo@2026');
      navigate(`/dashboard/${user.role}`);
    } catch (err: any) {
      setError(translateCurrent(err.message || 'Demo login failed'));
    } finally {
      setSubmitting(false);
    }
  };

  return <LocalizedView>{((
    <div className="min-h-screen bg-[#FAF9F5] py-10 px-4">
      <div className="max-w-5xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-forest hover:underline">
            <ArrowLeft className="w-4 h-4" /> Back to AgroMind AI Home
          </Link>
          <LanguageSelect />
        </div>

        <div className="grid lg:grid-cols-12 gap-6 items-start">
          {/* Login / Register Card */}
          <div className="lg:col-span-5 bg-white rounded-2xl border border-warm-border shadow-sm p-6">
            <div className="flex items-center gap-2.5 mb-5">
              <div className="w-9 h-9 rounded-xl bg-forest flex items-center justify-center">
                <Sprout className="w-5 h-5 text-leaf-bright" />
              </div>
              <div>
                <h1 className="font-display font-bold text-xl text-forest">AgroMind AI Access</h1>
                <p className="text-xs text-gray-500">JWT Authenticated · Role-Based Ecosystem</p>
              </div>
            </div>

            <div className="flex rounded-xl bg-warm p-1 mb-5 border border-warm-border">
              <button
                type="button"
                onClick={() => setMode('login')}
                className={`flex-1 py-2 text-xs font-bold rounded-lg flex items-center justify-center gap-1.5 ${
                  mode === 'login' ? 'bg-forest text-white' : 'text-gray-600'
                }`}
              >
                <LogIn className="w-3.5 h-3.5" /> Sign In
              </button>
              <button
                type="button"
                onClick={() => setMode('register')}
                className={`flex-1 py-2 text-xs font-bold rounded-lg flex items-center justify-center gap-1.5 ${
                  mode === 'register' ? 'bg-forest text-white' : 'text-gray-600'
                }`}
              >
                <UserPlus className="w-3.5 h-3.5" /> Register
              </button>
            </div>

            {error && (
              <div className="mb-4 p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 font-medium">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-3.5 text-sm">
              {mode === 'register' && (
                <>
                  <div>
                    <label className="text-xs font-semibold text-gray-700 block mb-1">Full Name</label>
                    <input
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="e.g. Ramesh Gowda"
                      className="w-full px-3.5 py-2.5 rounded-xl border border-warm-border focus:outline-none focus:border-forest"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs font-semibold text-gray-700 block mb-1">Role</label>
                      <select
                        value={role}
                        onChange={(e) => setRole(e.target.value)}
                        className="w-full px-3 py-2.5 rounded-xl border border-warm-border bg-white"
                      >
                        <option value="farmer">Farmer</option>
                        <option value="lab">Soil Lab</option>
                        <option value="collection_agent">Soil Collection Agent</option>
                        <option value="buyer">Buyer / Wholesaler</option>
                        <option value="transport">Transport Provider</option>
                        <option value="expert">Agricultural Expert</option>
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-semibold text-gray-700 block mb-1">Language</label>
                      <LanguageSelect className="w-full" />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs font-semibold text-gray-700 block mb-1">District</label>
                      <input
                        value={district}
                        onChange={(e) => setDistrict(e.target.value)}
                        className="w-full px-3 py-2 rounded-xl border border-warm-border"
                      />
                    </div>
                    <div>
                      <label className="text-xs font-semibold text-gray-700 block mb-1">State</label>
                      <input
                        value={stateName}
                        onChange={(e) => setStateName(e.target.value)}
                        className="w-full px-3 py-2 rounded-xl border border-warm-border"
                      />
                    </div>
                  </div>
                </>
              )}

              <div>
                <label className="text-xs font-semibold text-gray-700 block mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-warm-border focus:outline-none focus:border-forest"
                />
              </div>
              <div>
                <label className="text-xs font-semibold text-gray-700 block mb-1">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-warm-border focus:outline-none focus:border-forest"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full py-3 rounded-xl bg-forest text-white font-bold hover:bg-forest-light transition disabled:opacity-60"
              >
                {submitting ? 'Authenticating...' : mode === 'login' ? 'Sign In to Dashboard' : 'Create Account'}
              </button>
            </form>
          </div>

          {/* One-Click Demo Accounts Grid */}
          <div className="lg:col-span-7 bg-white rounded-2xl border border-warm-border shadow-sm p-6">
            <div className="flex items-center justify-between gap-2 mb-4">
              <div>
                <h2 className="font-display font-bold text-lg text-charcoal flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-gold" /> Instant Evaluator Demo Login
                </h2>
                <p className="text-xs text-gray-500">
                  Clearly labelled seeded Demonstration Data (Password: <code className="bg-warm px-1.5 py-0.5 rounded">AgroDemo@2026</code>)
                </p>
              </div>
              <span className="text-[11px] font-bold bg-amber-100 text-amber-900 px-2.5 py-1 rounded-full">
                {demoAccounts.length} Seeded Roles
              </span>
            </div>

            <div className="grid sm:grid-cols-2 gap-2.5 max-h-[420px] overflow-y-auto pr-1">
              {demoAccounts.map((acc) => (
                <button
                  key={acc.id}
                  onClick={() => quickDemoLogin(acc.email)}
                  disabled={submitting}
                  className="text-left p-3 rounded-xl border border-warm-border hover:border-forest hover:bg-leaf-soft/40 transition flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <div className="font-bold text-xs text-charcoal truncate">{acc.full_name}</div>
                    <div className="text-[11px] text-gray-500 truncate">{acc.email}</div>
                    <div className="text-[11px] text-gray-500">{acc.district}, {acc.state}</div>
                  </div>
                  <span className="shrink-0 text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-forest text-white">
                    {acc.role}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  ))}</LocalizedView>;
};
