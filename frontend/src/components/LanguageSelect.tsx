import React from 'react';
import { LANGUAGES, useLanguage } from '../context/LanguageContext';

export const LanguageSelect: React.FC<{ className?: string }> = ({ className = '' }) => {
  const { language, setLanguage } = useLanguage();
  const label = language === 'hi' ? 'भाषा' : language === 'kn' ? 'ಭಾಷೆ' : language === 'mr' ? 'भाषा' : 'Language';
  return (
    <label className="inline-flex items-center gap-2 text-xs font-semibold">
      <span className="sr-only">{label}</span>
      <select aria-label={label} value={language} onChange={(event) => setLanguage(event.target.value as (typeof LANGUAGES)[number]['code'])}
        className={`rounded-lg border border-warm-border bg-white/95 px-2.5 py-1.5 text-charcoal ${className}`}>
        {LANGUAGES.map(({ code, native }) => <option key={code} value={code}>{native}</option>)}
      </select>
    </label>
  );
};
