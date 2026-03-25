'use client';

import React, { useState, useEffect } from 'react';
import { 
  Activity, 
  Cpu, 
  Play, 
  RotateCcw, 
  CheckCircle2, 
  AlertCircle, 
  Loader2,
  Clock,
  Database,
  Terminal
} from 'lucide-react';
import { monitoringService } from '@/services/monitoring.service';
import { triggerPipeline, getJobStatus } from '@/services/pipeline.service';
import { modelService } from '@/services/model.service';
import { toast, Toaster } from 'react-hot-toast';

export default function PipelineMonitoringPage() {
  const [workers, setWorkers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeJob, setActiveJob] = useState<{id: string, type: 'analysis' | 'retraining'} | null>(null);
  const [jobProgress, setJobProgress] = useState<{status: string, progress: number, message: string} | null>(null);

  const fetchWorkerStatus = async () => {
    try {
      const response = await monitoringService.getWorkerStatus();
      if (response.success) {
        setWorkers(response.data.workers);
      }
    } catch (error) {
      console.error('Failed to fetch worker status', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchWorkerStatus();
    const interval = setInterval(fetchWorkerStatus, 5000);
    return () => clearInterval(interval);
  }, []);

  // Poll for job status
  useEffect(() => {
    if (!activeJob) return;

    const pollJob = async () => {
      try {
        const status = await getJobStatus(activeJob.id);
        setJobProgress({
          status: status.status,
          progress: status.progress,
          message: status.message || ''
        });

        if (['SUCCESS', 'FAILURE', 'REVOKED'].includes(status.status)) {
          if (status.status === 'SUCCESS') toast.success(`${activeJob.type === 'analysis' ? 'Analysis' : 'Retraining'} complete!`);
          if (status.status === 'FAILURE') toast.error(`Job failed: ${status.error}`);
          setActiveJob(null);
        }
      } catch (error) {
        console.error('Polling failed', error);
      }
    };

    const interval = setInterval(pollJob, 2000);
    return () => clearInterval(interval);
  }, [activeJob]);

  const handleStartAnalysis = async () => {
    try {
      const res = await triggerPipeline();
      setActiveJob({ id: res.job_id, type: 'analysis' });
      toast.success('Full analysis pipeline triggered');
    } catch (error: any) {
      toast.error(error.message);
    }
  };

  const handleStartRetraining = async () => {
    try {
      const res = await modelService.triggerRetraining();
      setActiveJob({ id: res.job_id, type: 'retraining' });
      toast.success('Model retraining triggered');
    } catch (error: any) {
      toast.error(error.message);
    }
  };

  return (
    <div className="container mx-auto py-8 px-4 max-w-5xl">
      <Toaster position="top-right" />
      
      <div className="mb-8">
        <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white flex items-center gap-3">
          <Activity className="text-emerald-500" />
          Pipeline Monitoring
        </h1>
        <p className="text-gray-500 dark:text-gray-400 mt-1 font-medium">
          Track background worker health and manually trigger system tasks.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        {/* Worker Status Overview */}
        <div className="md:col-span-2 bg-white dark:bg-gray-900 rounded-2xl border border-gray-200 dark:border-gray-800 shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Cpu size={18} className="text-blue-500" />
              <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Active Workers</h2>
            </div>
            <span className="text-[10px] font-bold bg-blue-100 text-blue-700 px-2 py-0.5 rounded-full uppercase">Live</span>
          </div>
          
          <div className="p-6">
            {loading ? (
              <div className="flex justify-center py-8">
                <Loader2 className="animate-spin text-gray-400" />
              </div>
            ) : (
              <div className="space-y-4">
                {workers.map((worker) => (
                  <div key={worker.name} className="flex items-center justify-between p-4 bg-gray-50 dark:bg-gray-800/50 rounded-xl border border-gray-100 dark:border-gray-800">
                    <div className="flex items-center gap-4">
                      <div className={`w-3 h-3 rounded-full ${
                        worker.status === 'idle' ? 'bg-green-500 shadow-[0_0_8px_rgba(34,197,94,0.5)]' : 
                        worker.status === 'busy' ? 'bg-blue-500 animate-pulse' : 'bg-red-500'
                      }`} />
                      <div>
                        <p className="text-sm font-bold text-gray-900 dark:text-white font-mono">{worker.name}</p>
                        <p className="text-xs text-gray-500 capitalize">{worker.status}</p>
                      </div>
                    </div>
                    <div className="text-right text-xs font-medium text-gray-500">
                      <p>{worker.active_tasks} Active Tasks</p>
                      <p>{worker.reserved_tasks} Queued</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Quick Actions Card */}
        <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-200 dark:border-gray-800 shadow-sm overflow-hidden flex flex-col">
          <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center gap-2">
            <Terminal size={18} className="text-purple-500" />
            <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Manual Override</h2>
          </div>
          <div className="p-6 flex-1 flex flex-col gap-4">
            <button 
              onClick={handleStartAnalysis}
              disabled={!!activeJob}
              className="w-full flex items-center justify-between p-4 bg-indigo-50 dark:bg-indigo-900/20 text-indigo-700 dark:text-indigo-300 rounded-xl border border-indigo-100 dark:border-indigo-900/30 hover:bg-indigo-100 transition-all disabled:opacity-50 group"
            >
              <div className="flex flex-col items-start">
                <span className="text-sm font-bold">Sync & Analyze</span>
                <span className="text-[10px] opacity-70">Process all new transactions</span>
              </div>
              <Play size={20} className="group-hover:translate-x-1 transition-transform" />
            </button>

            <button 
              onClick={handleStartRetraining}
              disabled={!!activeJob}
              className="w-full flex items-center justify-between p-4 bg-amber-50 dark:bg-amber-900/20 text-amber-700 dark:text-amber-300 rounded-xl border border-amber-100 dark:border-amber-900/30 hover:bg-amber-100 transition-all disabled:opacity-50 group"
            >
              <div className="flex flex-col items-start">
                <span className="text-sm font-bold">Retrain Models</span>
                <span className="text-[10px] opacity-70">Force update IF/AE/LSTM</span>
              </div>
              <RotateCcw size={20} className="group-hover:rotate-180 transition-transform duration-500" />
            </button>
          </div>
        </div>
      </div>

      {/* Active Job Progress */}
      {activeJob && (
        <div className="bg-slate-900 text-white rounded-2xl p-8 shadow-2xl border border-slate-800 animate-in fade-in slide-in-from-bottom-4">
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-4">
              <div className="w-12 h-12 bg-indigo-600 rounded-full flex items-center justify-center animate-pulse">
                <Activity size={24} />
              </div>
              <div>
                <h3 className="text-xl font-bold">Executing {activeJob.type === 'analysis' ? 'Full Data Sync' : 'Model Retraining'}</h3>
                <p className="text-slate-400 text-sm font-medium">Job ID: {activeJob.id}</p>
              </div>
            </div>
            <div className="text-right">
              <span className="text-3xl font-black text-indigo-400">{jobProgress?.progress || 0}%</span>
            </div>
          </div>

          <div className="w-full bg-slate-800 h-3 rounded-full overflow-hidden mb-4">
            <div 
              className="h-full bg-indigo-500 transition-all duration-500 ease-out"
              style={{ width: `${jobProgress?.progress || 0}%` }}
            />
          </div>

          <div className="flex items-center gap-2 text-slate-300 text-sm font-mono italic">
            <Loader2 size={14} className="animate-spin" />
            {jobProgress?.message || 'Warming up engines...'}
          </div>
        </div>
      )}

      {/* Pipeline Information */}
      {!activeJob && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="p-6 bg-gray-50 dark:bg-gray-800/30 rounded-2xl border border-gray-100 dark:border-gray-800">
            <div className="flex items-center gap-2 mb-4 text-gray-700 dark:text-gray-300">
              <Clock size={18} />
              <h3 className="font-bold">Next Scheduled Task</h3>
            </div>
            <p className="text-sm text-gray-500 mb-1">Weekly Drift Monitoring</p>
            <p className="text-xs font-bold text-indigo-600">Every Monday @ 6:00 AM UTC</p>
          </div>
          <div className="p-6 bg-gray-50 dark:bg-gray-800/30 rounded-2xl border border-gray-100 dark:border-gray-800">
            <div className="flex items-center gap-2 mb-4 text-gray-700 dark:text-gray-300">
              <Database size={18} />
              <h3 className="font-bold">Redis Backend</h3>
            </div>
            <p className="text-sm text-gray-500 mb-1">Task Queue Persistence</p>
            <div className="flex items-center gap-2 text-xs font-bold text-emerald-600">
              <CheckCircle2 size={14} />
              Connected & Healthy
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
