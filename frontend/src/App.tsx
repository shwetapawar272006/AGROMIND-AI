import React, { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { LanguageProvider, LocalizedView } from './context/LanguageContext';

const LandingPage = lazy(() => import('./pages/LandingPage').then((m) => ({ default: m.LandingPage })));
const AuthPage = lazy(() => import('./pages/AuthPage').then((m) => ({ default: m.AuthPage })));
const DashboardShell = lazy(() => import('./dashboards/RoleDashboards').then((m) => ({ default: m.DashboardShell })));

const ProtectedDashboard: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) {
    return <LocalizedView>{((
      <div className="min-h-screen flex items-center justify-center bg-[#FAF9F5] text-forest font-display font-bold">
        <LocalizedView>Loading AgroMind AI...</LocalizedView>
      </div>
    ))}</LocalizedView>;
  }
  if (!user) return <LocalizedView>{(<Navigate to="/auth" replace />)}</LocalizedView>;
  return <LocalizedView>{(<DashboardShell />)}</LocalizedView>;
};

export function App() {
  return (
    <AuthProvider>
      <LanguageProvider>
      <BrowserRouter>
        <Suspense fallback={<div className="min-h-screen flex items-center justify-center bg-[#FAF9F5] text-forest font-display font-bold"><LocalizedView>Loading AgroMind AI...</LocalizedView></div>}>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/auth" element={<AuthPage />} />
            <Route path="/dashboard/*" element={<ProtectedDashboard />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
      </LanguageProvider>
    </AuthProvider>
  );
}

export default App;
