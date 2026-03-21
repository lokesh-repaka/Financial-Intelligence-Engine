import React from 'react';
import { InsightsMetrics } from '@/types/insights';
import { Activity, ShieldAlert, Target, Percent, AlertTriangle } from 'lucide-react';

interface MetricsCardsProps {
  metrics: InsightsMetrics;
}

export const MetricsCards: React.FC<MetricsCardsProps> = ({ metrics }) => {
  const cards = [
    { label: 'Total Processed', value: metrics.total_processed, icon: Activity, color: 'text-blue-500' },
    { label: 'Anomalies Found', value: metrics.total_anomalies, icon: ShieldAlert, color: 'text-red-500' },
    { label: 'Anomaly Rate', value: `${metrics.anomaly_rate_pct}%`, icon: Percent, color: 'text-amber-500' },
    { label: 'Avg Confidence', value: `${Math.round((metrics.avg_confidence || 0) * 100)}%`, icon: Target, color: 'text-green-500' },
    { label: 'False Positive Risk', value: `${metrics.false_positive_risk_pct}%`, icon: AlertTriangle, color: 'text-purple-500' },
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
      {cards.map((card) => (
        <div key={card.label} className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 p-6 rounded-2xl shadow-sm">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-sm font-medium text-gray-500 dark:text-gray-400">{card.label}</p>
              <h3 className="text-2xl font-bold mt-1">{card.value}</h3>
            </div>
            <div className={`${card.color} p-2 bg-gray-50 dark:bg-gray-800 rounded-lg`}>
              <card.icon size={20} />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
};
