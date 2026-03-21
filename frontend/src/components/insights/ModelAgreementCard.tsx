import React from 'react';
import { ModelAgreementStats } from '@/types/insights';
import { ShieldCheck, UserCheck, Search } from 'lucide-react';

interface ModelAgreementCardProps {
  stats: ModelAgreementStats;
}

export const ModelAgreementCard: React.FC<ModelAgreementCardProps> = ({ stats }) => {
  const categories = [
    { 
      label: 'High Confidence', 
      value: stats.all_three_agree, 
      desc: 'All analytical engines agree. High priority for immediate forensic review.',
      icon: ShieldCheck, 
      color: 'text-red-500', 
      bg: 'bg-red-50 dark:bg-red-900/20' 
    },
    { 
      label: 'Medium Confidence', 
      value: stats.two_agree, 
      desc: 'Partial model agreement. Likely behavioral shift or complex pattern.',
      icon: UserCheck, 
      color: 'text-amber-500', 
      bg: 'bg-amber-50 dark:bg-amber-900/20' 
    },
    { 
      label: 'Low Confidence', 
      value: stats.one_agrees, 
      desc: 'Single signal anomalies (often ML-only). Potential false positives or subtle early-stage risks.',
      icon: Search, 
      color: 'text-blue-500', 
      bg: 'bg-blue-50 dark:bg-blue-900/20' 
    },
  ];

  return (
    <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl overflow-hidden shadow-sm flex flex-col h-full">
      <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800">
        <h3 className="text-sm font-bold uppercase tracking-wider text-gray-500">Anomaly Quality Buckets</h3>
      </div>
      <div className="flex-1 p-6 space-y-6">
        {categories.map((cat) => (
          <div key={cat.label} className="flex gap-4">
            <div className={`w-10 h-10 ${cat.bg} ${cat.color} rounded-xl flex items-center justify-center shrink-0`}>
              <cat.icon size={20} />
            </div>
            <div>
              <div className="flex items-baseline gap-2">
                <span className="text-lg font-bold">{cat.value}</span>
                <span className="text-sm font-medium text-gray-700 dark:text-gray-300">{cat.label}</span>
              </div>
              <p className="text-xs text-gray-500 mt-1 leading-relaxed">
                {cat.desc}
              </p>
            </div>
          </div>
        ))}
      </div>
      <div className="px-6 py-4 bg-gray-50 dark:bg-gray-800/50 border-t border-gray-100 dark:border-gray-800 text-[10px] text-gray-400 font-medium italic text-center">
        * Terms mapped to Model Agreement & Signal Strength
      </div>
    </div>
  );
};
