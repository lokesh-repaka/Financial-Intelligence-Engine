import React from 'react';
import { TopRiskyItem } from '@/types/dashboard';

interface TopRiskyTableProps {
  data: TopRiskyItem[];
  title: string;
}

export const TopRiskyTable: React.FC<TopRiskyTableProps> = ({ data, title }) => {
  return (
    <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-xl overflow-hidden shadow-sm">
      <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 flex justify-between items-center">
        <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300 uppercase tracking-wider">
          {title}
        </h3>
      </div>
      <table className="w-full text-left text-sm">
        <thead className="bg-gray-50 dark:bg-gray-800 text-gray-500 dark:text-gray-400 font-medium">
          <tr>
            <th className="px-6 py-3">Entity ID</th>
            <th className="px-6 py-3 text-right">Txns</th>
            <th className="px-6 py-3 text-right">Avg Score</th>
            <th className="px-6 py-3 text-right">High Risk</th>
            <th className="px-6 py-3 text-right">Total Amount</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
          {data.length === 0 ? (
            <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-400 italic">No data available</td></tr>
          ) : (
            data.map((item) => (
              <tr key={item.entity_id} className="hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors">
                <td className="px-6 py-4 font-medium">{item.entity_id}</td>
                <td className="px-6 py-4 text-right">{item.transaction_count}</td>
                <td className="px-6 py-4 text-right">
                  <span className={`font-bold ${
                    item.avg_score >= 70 ? 'text-red-500' : 
                    item.avg_score >= 40 ? 'text-amber-500' : 'text-green-500'
                  }`}>
                    {Math.round(item.avg_score)}
                  </span>
                </td>
                <td className="px-6 py-4 text-right">
                  {item.high_risk_count > 0 ? (
                    <span className="text-red-500 font-semibold">{item.high_risk_count}</span>
                  ) : (
                    <span className="text-gray-400">0</span>
                  )}
                </td>
                <td className="px-6 py-4 text-right font-mono text-gray-500">
                  ${item.total_amount.toLocaleString(undefined, { minimumFractionDigits: 0 })}
                </td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
};
