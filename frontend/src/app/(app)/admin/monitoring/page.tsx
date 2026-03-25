'use client';

import React, { useState, useEffect } from 'react';
import { DriftReport } from '@/types/monitoring';
import { monitoringService } from '@/services/monitoring.service';
import DriftStatusCard from '@/components/monitoring/DriftStatusCard';
import FeatureDriftChart from '@/components/monitoring/FeatureDriftChart';
import PredictionDriftChart from '@/components/monitoring/PredictionDriftChart';
import DriftHistoryTable from '@/components/monitoring/DriftHistoryTable';
import { Loader2, ShieldCheck, Activity } from 'lucide-react';
import { toast, Toaster } from 'react-hot-toast';

export default function MonitoringPage() {
  const [report, setReport] = useState<DriftReport | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchData = async () => {
    setLoading(true);
    try {
      const data = await monitoringService.getLatestDrift();
      setReport(data);
    } catch (error) {
      toast.error('Failed to load monitoring data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh]">
        <Loader2 className="h-12 w-12 animate-spin text-indigo-600 mb-4" />
        <p className="text-gray-500 font-medium">Loading model health telemetry...</p>
      </div>
    );
  }

  return (
    <main className="container mx-auto py-8 px-4 max-w-6xl">
      <Toaster position="top-right" />
      
      <div className="mb-8 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white flex items-center gap-3">
            <ShieldCheck className="text-indigo-600" />
            Model Health Monitor
          </h1>
          <p className="text-gray-500 dark:text-gray-400 mt-1 font-medium">
            Real-time telemetry comparing production data against training baselines.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs font-bold text-gray-400 bg-gray-50 dark:bg-gray-800 px-3 py-1.5 rounded-full border border-gray-100 dark:border-gray-700">
          <Activity size={14} className="text-emerald-500" />
          Last Updated: {report?.report_date ? new Date(report.report_date).toLocaleString() : 'Never'}
        </div>
      </div>

      {/* Hero Stats */}
      <DriftStatusCard />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-8">
        <div className="lg:col-span-2">
          <FeatureDriftChart feature_drift_scores={report?.feature_drift_scores || {}} />
        </div>
        <div className="lg:col-span-1">
          <PredictionDriftChart prediction_drift_score={report?.prediction_drift_score || 0} />
        </div>
      </div>

      <DriftHistoryTable />
    </main>
  );
}
