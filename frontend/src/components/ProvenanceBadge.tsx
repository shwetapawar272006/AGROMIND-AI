import React from 'react';
import { LocalizedView, translateCurrent } from '../context/LanguageContext';
import { Database, Radio, Cpu, FlaskConical, History, UserCheck, Sparkles } from 'lucide-react';

interface Props {
  type?: string;
  timestamp?: string;
}

export const ProvenanceBadge: React.FC<Props> = ({ type = 'Live Platform Database', timestamp }) => {
  const low = type.toLowerCase();
  let style = 'bg-emerald-50 text-forest border-emerald-200';
  let Icon = Database;

  if (low.includes('live')) {
    style = 'bg-emerald-100 text-forest border-emerald-300';
    Icon = Radio;
  } else if (low.includes('model')) {
    style = 'bg-indigo-50 text-indigo-800 border-indigo-200';
    Icon = Cpu;
  } else if (low.includes('lab')) {
    style = 'bg-teal-50 text-teal-800 border-teal-200';
    Icon = FlaskConical;
  } else if (low.includes('historical')) {
    style = 'bg-amber-50 text-amber-800 border-amber-200';
    Icon = History;
  } else if (low.includes('user')) {
    style = 'bg-orange-50 text-orange-800 border-orange-200';
    Icon = UserCheck;
  } else if (low.includes('demo')) {
    style = 'bg-yellow-50 text-yellow-900 border-yellow-300';
    Icon = Sparkles;
  }

  return <LocalizedView>{((
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${style}`}>
      <Icon className="w-3 h-3" />
      <span>{translateCurrent(type)}</span>
      {timestamp && <span className="opacity-70">· {new Date(timestamp).toLocaleDateString()}</span>}
    </span>
  ))}</LocalizedView>;
};
