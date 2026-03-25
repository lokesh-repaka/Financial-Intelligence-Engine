"use client";

import React, { useState, useEffect } from 'react';
import { useParams } from 'next/navigation';
import { getAnomalyDetail } from '@/services/anomaly.service';
import { NarrativeCard } from '@/components/anomalies/NarrativeCard';
import { AgentThoughtTrail } from '@/components/anomalies/AgentThoughtTrail';
import { AnomalyFeedbackActions } from '@/components/anomalies/AnomalyFeedbackActions';
import { DollarSign, ShieldAlert, Database, History } from 'lucide-react';
import Link from 'next/link';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export default function AnomalyDetailPage() {
  const { id } = useParams();
  const [detail, setDetail] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function fetchDetail() {
      if (!id) return;
      setIsLoading(true);
      try {
        const data = await getAnomalyDetail(id as string);
        setDetail(data);
      } catch (err) {
        console.error(err);
      } finally {
        setIsLoading(false);
      }
    }
    fetchDetail();
  }, [id]);

  if (isLoading) return <div className="p-20 text-center animate-pulse text-gray-400">Loading forensic details...</div>;
  if (!detail) return <div className="p-20 text-center text-red-500 font-bold">Anomaly evidence not found.</div>;

  const { anomaly, transaction, features, agent_thoughts, agent_narrative, tools_used } = detail;

  const featureItems = [
    { label: 'Z-Score (Statistical)', value: features.z_score !== undefined ? features.z_score.toFixed(2) : 'Insufficient data' },
    { label: 'Deviation Ratio', value: features.deviation_ratio !== undefined ? `${features.deviation_ratio.toFixed(1)}x` : 'Insufficient data' },
    { label: 'Rolling Avg (30d)', value: features.rolling_avg_30d !== undefined ? `$${features.rolling_avg_30d.toFixed(2)}` : 'Insufficient data' },
    { label: 'Txns (Last 24h)', value: features.txn_count_last_24h ?? 'N/A' },
  ];

  return (
    <main className="p-8 max-w-5xl mx-auto space-y-8 pb-32">
      <header className="flex items-center justify-between">
        <Link href="/anomalies" className="text-sm font-bold text-gray-400 hover:text-gray-600 transition-colors flex items-center gap-1">
          ← Back to Anomalies
        </Link>
        <div className="flex items-center gap-2 text-[10px] font-black uppercase tracking-widest text-gray-400 bg-gray-50 dark:bg-gray-800 px-3 py-1 rounded-full border border-gray-100 dark:border-gray-700">
          <Database size={12} />
          {tools_used?.data_quality || 'Standard Quality'}
        </div>
      </header>

      <div className="flex flex-col md:flex-row justify-between items-start gap-6">
        <div>
          <h1 className="text-4xl font-black tracking-tight">Forensic Analysis</h1>
          <p className="text-gray-500 font-medium mt-1 uppercase text-xs tracking-widest">Tracking ID: {transaction.transaction_id}</p>
        </div>
        <div className="flex items-center gap-4 bg-white dark:bg-gray-900 p-4 rounded-2xl border border-gray-100 dark:border-gray-800 shadow-sm">
          <div className="w-12 h-12 bg-green-50 dark:bg-green-900/20 rounded-xl flex items-center justify-center text-green-600">
            <DollarSign size={24} />
          </div>
          <div className="text-right">
            <div className="text-2xl font-black">${transaction.amount.toLocaleString()}</div>
            <div className="text-[10px] font-bold text-gray-400 uppercase tracking-tighter">{new Date(transaction.date).toLocaleString()}</div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        <div className="lg:col-span-2">
          <NarrativeCard 
            narrative={agent_narrative}
            riskLevel={anomaly.risk_level}
            confidence={anomaly.confidence}
            toolsUsed={tools_used}
            ruleScore={anomaly.rule_score}
            statScore={anomaly.stat_score}
            mlScore={anomaly.ml_score}
            hybridScore={anomaly.hybrid_score}
          />
        </div>
        <div className="lg:col-span-1">
          <AnomalyFeedbackActions anomalyId={anomaly.id} />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        {/* Transaction Context */}
        <div className="space-y-4">
          <div className="flex items-center gap-2 text-gray-400">
            <ShieldAlert size={16} />
            <h3 className="text-xs font-black uppercase tracking-widest">Financial Context</h3>
          </div>
          <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl overflow-hidden shadow-sm divide-y divide-gray-100 dark:divide-gray-800">
            {[
              ['User ID', transaction.user_id],
              ['Vendor ID', transaction.vendor_id],
              ['Account ID', transaction.account_id],
              ['Type', transaction.transaction_type],
              ['Potential Impact', anomaly.risk_level === 'Low' ? 'Minimal' : `$${transaction.amount.toLocaleString()} (Direct Exposure)`],
            ].map(([label, value]) => (
              <div key={label} className="px-6 py-4 flex justify-between items-center text-sm">
                <dt className="text-gray-500 font-medium">{label}</dt>
                <dd className="font-bold text-gray-900 dark:text-white">{value}</dd>
              </div>
            ))}
          </div>
        </div>

        {/* Computed Features */}
        <div className="space-y-4">
          <div className="flex items-center gap-2 text-gray-400">
            <History size={16} />
            <h3 className="text-xs font-black uppercase tracking-widest">Behavioral Indicators</h3>
          </div>
          <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl overflow-hidden shadow-sm divide-y divide-gray-100 dark:divide-gray-800">
            {featureItems.map((item) => (
              <div key={item.label} className="px-6 py-4 flex justify-between items-center text-sm">
                <dt className="text-gray-500 font-medium">{item.label}</dt>
                <dd className={cn(
                  "font-bold",
                  item.value === 'Insufficient data' ? "text-amber-500 italic font-medium" : "text-gray-900 dark:text-white"
                )}>
                  {item.value}
                </dd>
              </div>
            ))}
          </div>
        </div>
      </div>

      <AgentThoughtTrail thoughts={agent_thoughts} />
    </main>
  );
}
