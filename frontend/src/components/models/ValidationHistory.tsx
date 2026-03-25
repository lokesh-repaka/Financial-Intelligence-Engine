'use client';

import React, { useState, useEffect } from 'react';
import { ValidationHistoryItem } from '@/types/validation';
import { validationService } from '@/services/validation.service';
import { CheckCircle, AlertTriangle, XCircle, Loader2, Clock } from 'lucide-react';

const ValidationHistory: React.FC = () => {
  const [history, setHistory] = useState<ValidationHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        const data = await validationService.getHistory();
        setHistory(data);
      } catch (error) {
        console.error('Failed to fetch validation history', error);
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
        <p className="text-gray-500 dark:text-gray-400">No validation history found.</p>
      </div>
    );
  }

  const getStatusIcon = (item: ValidationHistoryItem) => {
    if (item.passed) return <CheckCircle className="h-4 w-4 text-green-500" />;
    if (item.severity === 'critical') return <XCircle className="h-4 w-4 text-red-500" />;
    return <AlertTriangle className="h-4 w-4 text-amber-500" />;
  };

  return (
    <div className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-800 overflow-hidden mt-8">
      <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center gap-2">
        <Clock size={18} className="text-gray-500" />
        <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Data Validation Audit Log</h2>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="bg-gray-50 dark:bg-gray-800/50 text-gray-500 dark:text-gray-400 font-medium">
              <th className="px-6 py-3">Timestamp</th>
              <th className="px-6 py-3">Suite</th>
              <th className="px-6 py-3">Status</th>
              <th className="px-6 py-3">Severity</th>
              <th className="px-6 py-3">Issues</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
            {history.map((item, index) => (
              <tr key={index} className="hover:bg-gray-50 dark:hover:bg-gray-800/30 transition-colors">
                <td className="px-6 py-4 whitespace-nowrap text-gray-600 dark:text-gray-300">
                  {new Date(item.timestamp).toLocaleString()}
                </td>
                <td className="px-6 py-4 whitespace-nowrap font-mono text-xs">
                  {item.suite}
                </td>
                <td className="px-6 py-4 whitespace-nowrap">
                  <div className="flex items-center gap-2">
                    {getStatusIcon(item)}
                    <span className={item.passed ? 'text-green-600' : 'text-red-600'}>
                      {item.passed ? 'Passed' : 'Failed'}
                    </span>
                  </div>
                </td>
                <td className="px-6 py-4 whitespace-nowrap capitalize">
                  {item.severity}
                </td>
                <td className="px-6 py-4 whitespace-nowrap text-gray-500">
                  {item.failed_count > 0 ? `${item.failed_count} expectations failed` : 'All passed'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default ValidationHistory;
