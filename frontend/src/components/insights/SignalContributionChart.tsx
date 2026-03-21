"use client";

import React from 'react';
import { 
  PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend
} from 'recharts';
import { SignalContribution } from '@/types/insights';

interface SignalContributionChartProps {
  data: SignalContribution;
}

export const SignalContributionChart: React.FC<SignalContributionChartProps> = ({ data }) => {
  const chartData = [
    { name: 'Rule Engine', value: data.rule_pct, color: '#2dd4bf', avg: data.rule_avg_score }, // Vibrant Teal
    { name: 'Statistical', value: data.stat_pct, color: '#f59e0b', avg: data.stat_avg_score }, // Vibrant Amber
    { name: 'ML Model', value: data.ml_pct, color: '#6366f1', avg: data.ml_avg_score },      // Deep Indigo
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-6 w-full h-full">
      {/* Decision Contribution Donut */}
      <div className="h-[400px] p-6 bg-white dark:bg-gray-900 rounded-2xl border border-gray-200 dark:border-gray-800 shadow-sm flex flex-col">
        <h3 className="text-sm font-bold uppercase tracking-wider text-gray-500 mb-6">Decision Contribution</h3>
        <div className="flex-1 min-h-0">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={chartData}
                cx="50%"
                cy="45%"
                innerRadius={65}
                outerRadius={90}
                paddingAngle={5}
                dataKey="value"
              >
                {chartData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip 
                contentStyle={{ backgroundColor: '#1f2937', border: 'none', borderRadius: '8px', color: '#fff' }}
                formatter={(value: number) => [`${value.toFixed(1)}%`, 'Contribution']}
              />
              <Legend verticalAlign="bottom" align="center" />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Top Risk Drivers */}
      <div className="h-[400px] flex flex-col p-6 bg-white dark:bg-gray-900 rounded-2xl border border-gray-200 dark:border-gray-800 shadow-sm">
        <h3 className="text-sm font-bold uppercase tracking-wider text-gray-500 mb-6">Top Risk Drivers</h3>
        <div className="flex-1 space-y-6 overflow-y-auto pr-2">
          {data.top_drivers?.map((driver, idx) => (
            <div key={idx} className="flex flex-col gap-2">
              <div className="flex items-center justify-between">
                <span className="text-sm font-bold text-gray-800 dark:text-gray-200">{driver.name}</span>
                <span className="text-xs font-bold text-indigo-500 bg-indigo-50 dark:bg-indigo-900/30 px-2 py-1 rounded">{driver.count} Incidents</span>
              </div>
              <div className="h-2 w-full bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
                <div 
                  className="h-full bg-indigo-500 rounded-full transition-all duration-1000 ease-out" 
                  style={{ width: `${(driver.count / (data.top_drivers[0]?.count || 1)) * 100}%` }}
                />
              </div>
            </div>
          ))}
          {(!data.top_drivers || data.top_drivers.length === 0) && (
            <div className="h-full flex items-center justify-center text-sm text-gray-400">
              No risk drivers evaluated yet.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
