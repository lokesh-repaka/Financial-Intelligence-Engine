'use client';

import React from 'react';
import { BarChart3 } from 'lucide-react';

interface FeatureDriftChartProps {
  feature_drift_scores: Record<string, number>;
}

const FeatureDriftChart: React.FC<FeatureDriftChartProps> = ({ feature_drift_scores }) => {
  const features = Object.entries(feature_drift_scores).sort((a, b) => b[1] - a[1]);

  const getStatusColor = (score: number) => {
    if (score > 0.3) return 'bg-red-500';
    if (score > 0.15) return 'bg-amber-500';
    return 'bg-green-500';
  };

  const getStatusLabel = (score: number) => {
    if (score > 0.3) return 'Significant Drift';
    if (score > 0.15) return 'Minor Drift';
    return 'Stable';
  };

  return (
    <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm p-6">
      <div className="flex items-center gap-2 mb-6">
        <BarChart3 size={18} className="text-indigo-500" />
        <h3 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Feature Drift Scores</h3>
      </div>

      <div className="space-y-5">
        {features.length > 0 ? (
          features.map(([feature, score]) => (
            <div key={feature} className="space-y-1.5">
              <div className="flex justify-between items-end">
                <span className="text-xs font-bold text-gray-600 dark:text-gray-400 font-mono uppercase tracking-tighter">
                  {feature.replace(/_/g, ' ')}
                </span>
                <div className="flex items-center gap-2">
                  <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded uppercase ${
                    score > 0.3 ? 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400' :
                    score > 0.15 ? 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400' :
                    'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'
                  }`}>
                    {getStatusLabel(score)}
                  </span>
                  <span className="text-xs font-bold font-mono text-gray-500">{score.toFixed(3)}</span>
                </div>
              </div>
              <div className="w-full bg-gray-100 dark:bg-gray-800 h-2 rounded-full overflow-hidden">
                <div 
                  className={`h-full rounded-full transition-all duration-1000 ${getStatusColor(score)}`}
                  style={{ width: `${Math.min(100, score * 100)}%` }}
                />
              </div>
            </div>
          ))
        ) : (
          <div className="text-center py-8 border-2 border-dashed border-gray-100 dark:border-gray-800 rounded-xl">
            <p className="text-sm text-gray-400 italic font-medium">No feature scores available</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default FeatureDriftChart;
