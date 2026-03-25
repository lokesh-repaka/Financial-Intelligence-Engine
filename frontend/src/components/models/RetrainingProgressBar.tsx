'use client';

import React, { useState, useEffect } from 'react';
import { modelService } from '@/services/model.service';
import { 
  RefreshCcw, 
  Calendar, 
  Database, 
  ArrowUpRight, 
  Loader2,
  CheckCircle2,
  AlertCircle
} from 'lucide-react';
import { toast } from 'react-hot-toast';

const RetrainingProgressBar: React.FC = () => {
  const [summary, setSummary] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [triggering, setTriggering] = useState(false);

  const fetchSummary = async () => {
    try {
      const data = await modelService.getTrainingSummary();
      setSummary(data);
    } catch (error) {
      console.error('Failed to fetch training summary', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, []);

  const handleTriggerNow = async () => {
    setTriggering(true);
    try {
      await modelService.triggerRetraining();
      toast.success('Retraining task queued successfully');
      fetchSummary();
    } catch (error: any) {
      toast.error(error.message || 'Failed to trigger retraining');
    } finally {
      setTriggering(false);
    }
  };

  if (loading) return null;

  const percentage = summary?.percentage_to_threshold || 0;
  const isThresholdMet = percentage >= 100;

  return (
    <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-200 dark:border-gray-800 shadow-sm p-6 mb-8 overflow-hidden relative">
      {/* Decorative background icon */}
      <Database className="absolute -right-4 -bottom-4 w-32 h-32 text-gray-50 dark:text-gray-800/50 -rotate-12 pointer-events-none" />
      
      <div className="relative z-10">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6 mb-6">
          <div className="flex items-start gap-4">
            <div className={`w-12 h-12 rounded-xl flex items-center justify-center ${isThresholdMet ? 'bg-emerald-50 dark:bg-emerald-900/20 text-emerald-600' : 'bg-indigo-50 dark:bg-indigo-900/20 text-indigo-600'}`}>
              <RefreshCcw className={triggering ? 'animate-spin' : ''} size={24} />
            </div>
            <div>
              <h2 className="text-xl font-bold text-gray-900 dark:text-white">Continuous Retraining</h2>
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-1">
                <div className="flex items-center gap-1.5 text-xs font-medium text-gray-500">
                  <Calendar size={14} />
                  Last: {summary?.last_training_date ? new Date(summary.last_training_date).toLocaleDateString() : 'Initial Build'}
                </div>
                <div className="flex items-center gap-1.5 text-xs font-medium text-gray-500">
                  <Calendar size={14} className="text-indigo-500" />
                  Next Scheduled: Sunday 00:00 UTC
                </div>
              </div>
            </div>
          </div>
          
          <button 
            onClick={handleTriggerNow}
            disabled={triggering}
            className={`inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-bold transition-all shadow-lg ${
              isThresholdMet 
                ? 'bg-emerald-600 hover:bg-emerald-700 text-white shadow-emerald-500/20' 
                : 'bg-gray-900 dark:bg-white text-white dark:text-gray-900 hover:opacity-90 shadow-gray-500/20'
            } disabled:opacity-50`}
          >
            {triggering ? <Loader2 size={18} className="animate-spin" /> : <ArrowUpRight size={18} />}
            Trigger Retraining Now
          </button>
        </div>

        <div className="space-y-3">
          <div className="flex justify-between items-end">
            <div>
              <p className="text-sm font-bold text-gray-700 dark:text-gray-300">New Data Volume</p>
              <p className="text-xs text-gray-500 font-medium">
                {summary?.new_transactions_count?.toLocaleString() || 0} / {summary?.retraining_threshold?.toLocaleString() || 10000} transactions since last run
              </p>
            </div>
            <span className={`text-sm font-black ${isThresholdMet ? 'text-emerald-600' : 'text-indigo-600'}`}>
              {percentage}%
            </span>
          </div>
          
          <div className="w-full bg-gray-100 dark:bg-gray-800 h-4 rounded-full overflow-hidden border border-gray-200/50 dark:border-gray-700/50">
            <div 
              className={`h-full transition-all duration-1000 ease-out relative ${
                isThresholdMet ? 'bg-emerald-500' : 'bg-indigo-500'
              }`}
              style={{ width: `${percentage}%` }}
            >
              <div className="absolute inset-0 bg-white/20 animate-pulse" />
            </div>
          </div>
          
          <div className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-widest">
            {isThresholdMet ? (
              <>
                <CheckCircle2 size={12} className="text-emerald-500" />
                <span className="text-emerald-600">Threshold met — Ready for optimization</span>
              </>
            ) : (
              <>
                <AlertCircle size={12} className="text-gray-400" />
                <span className="text-gray-500">Pipeline idle — Waiting for data growth</span>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default RetrainingProgressBar;
