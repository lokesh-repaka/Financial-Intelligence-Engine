"use client";

import React, { useState, useEffect } from 'react';
import { listAnomalies, getExportCsvUrl } from '@/services/anomaly.service';
import { AnomalyListItem } from '@/types/dashboard';
import { RiskBadge } from '@/components/anomalies/RiskBadge';
import { Download } from 'lucide-react';
import Link from 'next/link';

export default function AnomaliesPage() {
  const [anomalies, setAnomalies] = useState<AnomalyListItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);

  useEffect(() => {
    async function fetchAnomalies() {
      setIsLoading(true);
      try {
        const data = await listAnomalies({ page, limit: 20 });
        setAnomalies(data.items);
        setTotal(data.total);
      } catch (err) {
        console.error(err);
      } finally {
        setIsLoading(false);
      }
    }
    fetchAnomalies();
  }, [page]);

  return (
    <main className="p-8 max-w-7xl mx-auto space-y-6">
      <header className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold text-gray-900 dark:text-white">Detected Anomalies</h1>
          <div className="text-sm text-gray-500 mt-1">Total: {total} identified</div>
        </div>
        <a 
          href={getExportCsvUrl()} 
          target="_blank"
          className="flex items-center gap-2 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 px-4 py-2 rounded-xl text-sm font-bold hover:bg-gray-50 transition-all shadow-sm"
        >
          <Download size={16} />
          Export CSV
        </a>
      </header>

      <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-xl overflow-hidden shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="bg-gray-50 dark:bg-gray-800 text-gray-500 dark:text-gray-400 font-medium border-b border-gray-200 dark:border-gray-800">
            <tr>
              <th className="px-6 py-3">Date</th>
              <th className="px-6 py-3">User</th>
              <th className="px-6 py-3">Vendor</th>
              <th className="px-6 py-3 text-right">Amount</th>
              <th className="px-6 py-3 text-center">Risk</th>
              <th className="px-6 py-3 text-right">Score</th>
              <th className="px-6 py-3"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
            {isLoading ? (
              <tr><td colSpan={7} className="px-6 py-12 text-center text-gray-400">Loading anomalies...</td></tr>
            ) : anomalies.length === 0 ? (
              <tr><td colSpan={7} className="px-6 py-12 text-center text-gray-400">No anomalies found.</td></tr>
            ) : (
              anomalies.map((item) => (
                <tr key={item.id} className="hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors">
                  <td className="px-6 py-4 whitespace-nowrap text-gray-500">
                    {new Date(item.date).toLocaleDateString()}
                  </td>
                  <td className="px-6 py-4 font-medium">{item.user_id}</td>
                  <td className="px-6 py-4 text-gray-500">{item.vendor_id}</td>
                  <td className="px-6 py-4 text-right font-mono">
                    ${item.amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                  </td>
                  <td className="px-6 py-4 text-center">
                    <RiskBadge level={item.risk_level} />
                  </td>
                  <td className="px-6 py-4 text-right">
                    <span className={`font-bold ${
                      item.hybrid_score >= 70 ? 'text-red-500' : 
                      item.hybrid_score >= 40 ? 'text-amber-500' : 'text-green-500'
                    }`}>
                      {Math.round(item.hybrid_score)}
                    </span>
                  </td>
                  <td className="px-6 py-4 text-right">
                    <Link 
                      href={`/anomalies/${item.id}`}
                      className="text-blue-500 hover:text-blue-600 font-medium"
                    >
                      Details
                    </Link>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </main>
  );
}
