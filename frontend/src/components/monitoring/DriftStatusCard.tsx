'use client';

import React, { useState, useEffect } from 'react';
import { DriftReport } from '@/types/monitoring';
import { monitoringService } from '@/services/monitoring.service';
import { AlertTriangle, CheckCircle, XCircle, Loader2, RefreshCw, BarChart3, TrendingUp, ExternalLink } from 'lucide-react';

const DriftStatusCard: React.FC = () => {
  const [report, setReport] = useState<DriftReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);

  const fetchDrift = async () => {
    setLoading(true);
    try {
      const data = await monitoringService.getLatestDrift();
      setReport(data);
    } catch (error) {
      console.error('Failed to fetch drift report', error);
    } finally {
      setLoading(false);
    }
  };

  const runCheck = async () => {
    setRunning(true);
    try {
      const data = await monitoringService.runDriftCheck();
      setReport(data);
    } catch (error) {
      console.error('Failed to run drift check', error);
    } finally {
      setRunning(false);
    }
  };

  useEffect(() => {
    fetchDrift();
  }, []);

  const openFullReport = () => {
    if (!report?.report_path) return;
    const url = `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'}/monitoring/drift/report/${report.report_path}`;
    window.open(url, '_blank');
  };

  if (loading) {
    return (
      <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 p-8 flex flex-col items-center justify-center min-h-[200px]">
        <Loader2 className="h-8 w-8 animate-spin text-indigo-600 mb-4" />
        <p className="text-gray-500 dark:text-gray-400 font-medium text-sm">Analyzing production data drift...</p>
      </div>
    );
  }

  const isDrifted = report?.overall_drift_detected || (report?.prediction_drift_score || 0) > 0.15;

  return (
    <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm overflow-hidden mb-8">
      <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <TrendingUp size={18} className="text-indigo-500" />
          <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Model Monitoring (Drift)</h2>
        </div>
        <div className="flex items-center gap-4">
          {report?.report_path && (
            <button 
              onClick={openFullReport}
              className="text-xs font-bold text-gray-500 hover:text-indigo-600 flex items-center gap-1 transition-colors"
            >
              Full Report <ExternalLink size={12} />
            </button>
          )}
          <button 
            onClick={runCheck}
            disabled={running}
            className="text-xs font-bold text-indigo-600 dark:text-indigo-400 hover:text-indigo-700 flex items-center gap-1 bg-indigo-50 dark:bg-indigo-900/30 px-3 py-1.5 rounded-lg transition-all disabled:opacity-50"
          >
            {running ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
            {running ? 'Running...' : 'Run Analysis'}
          </button>
        </div>
      </div>

      <div className="p-6">
        <div className="flex flex-col md:flex-row gap-8">
          {/* Status Indicator */}
          <div className="flex-1 space-y-4">
            <div className={`p-4 rounded-xl flex items-center gap-4 ${
              !isDrifted ? 'bg-green-50 dark:bg-green-900/20 border border-green-100 dark:border-green-900/30' : 
              'bg-amber-50 dark:bg-amber-900/20 border border-amber-100 dark:border-amber-900/30'
            }`}>
              {!isDrifted ? (
                <CheckCircle className="h-10 w-10 text-green-500" />
              ) : (
                <AlertTriangle className="h-10 w-10 text-amber-500" />
              )}
              <div>
                <p className={`text-lg font-bold ${!isDrifted ? 'text-green-700 dark:text-green-400' : 'text-amber-700 dark:text-amber-400'}`}>
                  {!isDrifted ? 'System Stable' : 'Drift Warning'}
                </p>
                <p className="text-sm text-gray-600 dark:text-gray-400">
                  {report?.recommendation || 'No data available'}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="bg-gray-50 dark:bg-gray-800/50 p-4 rounded-xl border border-gray-100 dark:border-gray-800">
                <p className="text-[10px] font-bold text-gray-400 uppercase tracking-tight">Prediction Drift</p>
                <p className="text-2xl font-bold text-gray-800 dark:text-gray-100">
                  {(report?.prediction_drift_score || 0).toFixed(3)}
                </p>
                <div className="mt-2 w-full bg-gray-200 dark:bg-gray-700 h-1.5 rounded-full overflow-hidden">
                  <div 
                    className={`h-full rounded-full ${report?.prediction_drift_score && report.prediction_drift_score > 0.15 ? 'bg-red-500' : 'bg-green-500'}`}
                    style={{ width: `${Math.min(100, (report?.prediction_drift_score || 0) * 200)}%` }}
                  />
                </div>
              </div>
              <div className="bg-gray-50 dark:bg-gray-800/50 p-4 rounded-xl border border-gray-100 dark:border-gray-800">
                <p className="text-[10px] font-bold text-gray-400 uppercase tracking-tight">Last Analysis</p>
                <p className="text-sm font-bold text-gray-800 dark:text-gray-100 mt-2">
                  {report?.report_date ? new Date(report.report_date).toLocaleDateString() : 'Never'}
                </p>
                <p className="text-[10px] text-gray-500 mt-1">
                   {report?.report_date ? new Date(report.report_date).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'}) : '--'}
                </p>
              </div>
            </div>
          </div>

          {/* Feature Drift List */}
          <div className="flex-1 border-l border-gray-100 dark:border-gray-800 pl-0 md:pl-8">
            <h3 className="text-xs font-bold text-gray-500 uppercase mb-4 flex items-center gap-2">
              <BarChart3 size={14} /> Feature Drift Scores
            </h3>
            <div className="space-y-3">
              {report?.feature_drift_scores && Object.entries(report.feature_drift_scores).length > 0 ? (
                Object.entries(report.feature_drift_scores).map(([feature, score]) => (
                  <div key={feature} className="space-y-1">
                    <div className="flex justify-between text-[11px] font-medium">
                      <span className="text-gray-600 dark:text-gray-400 font-mono">{feature}</span>
                      <span className={score > 0.3 ? 'text-red-500' : 'text-gray-500'}>{score.toFixed(3)}</span>
                    </div>
                    <div className="w-full bg-gray-100 dark:bg-gray-800 h-1.5 rounded-full overflow-hidden">
                      <div 
                        className={`h-full rounded-full ${score > 0.3 ? 'bg-red-500' : score > 0.15 ? 'bg-amber-500' : 'bg-indigo-500'}`}
                        style={{ width: `${Math.min(100, score * 100)}%` }}
                      />
                    </div>
                  </div>
                ))
              ) : (
                <p className="text-sm text-gray-500 italic py-4">No feature data recorded for analysis.</p>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default DriftStatusCard;
