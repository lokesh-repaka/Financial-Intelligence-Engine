'use client';

import React, { useState, useEffect } from 'react';
import { DriftReport } from '@/types/monitoring';
import { monitoringService } from '@/services/monitoring.service';
import { CheckCircle, AlertTriangle, ExternalLink, History, Loader2 } from 'lucide-react';

const DriftHistoryTable: React.FC = () => {
  const [history, setHistory] = useState<DriftReport[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        const data = await monitoringService.getHistory();
        setHistory(data);
      } catch (error) {
        console.error('Failed to fetch drift history', error);
      } finally {
        setLoading(false);
      }
    };

    fetchHistory();
  }, []);

  if (loading) {
    return (
      <div className="flex justify-center py-8">
        <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
      </div>
    );
  }

  if (history.length === 0) {
    return (
      <div className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-800 p-8 text-center">
        <p className="text-gray-500 dark:text-gray-400">No drift monitoring history available.</p>
      </div>
    );
  }

  const openReport = (filename: string) => {
    const url = `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'}/monitoring/drift/report/${filename}`;
    window.open(url, '_blank');
  };

  return (
    <div className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-800 overflow-hidden mt-8">
      <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center gap-2">
        <History size={18} className="text-gray-500" />
        <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Model Monitoring History</h2>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="bg-gray-50 dark:bg-gray-800/50 text-gray-500 dark:text-gray-400 font-medium">
              <th className="px-6 py-3">Date</th>
              <th className="px-6 py-3">Status</th>
              <th className="px-6 py-3">Prediction Drift</th>
              <th className="px-6 py-3">Drifted Features</th>
              <th className="px-6 py-3">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
            {history.map((item, index) => (
              <tr key={index} className="hover:bg-gray-50 dark:hover:bg-gray-800/30 transition-colors">
                <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-300">
                  {new Date(item.report_date).toLocaleString()}
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="flex items-center gap-2">
                    {!item.overall_drift_detected ? (
                      <CheckCircle className="h-4 w-4 text-green-500" />
                    ) : (
                      <AlertTriangle className="h-4 w-4 text-amber-500" />
                    )}
                    <span className={!item.overall_drift_detected ? 'text-green-600' : 'text-amber-600'}>
                      {!item.overall_drift_detected ? 'Stable' : 'Drifted'}
                    </span>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap font-mono">
                  {item.prediction_drift_score.toFixed(4)}
                </td>
                <td className="px-6 py-4 text-gray-500 max-w-xs truncate">
                  {item.drifted_features.length > 0 ? item.drifted_features.join(', ') : 'None'}
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  {item.report_path && (
                    <button 
                      onClick={() => openReport(item.report_path!)}
                      className="text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-1"
                    >
                      Report <ExternalLink size={12} />
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default DriftHistoryTable;
