"use client";

import React, { useState, useEffect } from 'react';
import { getJobStatus } from '@/services/pipeline.service';
import { CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';

interface PipelineProgressProps {
  jobId: string;
  onComplete?: () => void;
  onFailure?: (error: string) => void;
}

export const PipelineProgress: React.FC<PipelineProgressProps> = ({ jobId, onComplete, onFailure }) => {
  const [status, setStatus] = useState<string>('PENDING');
  const [progress, setProgress] = useState<number>(0);
  const [message, setMessage] = useState<string>('Initializing...');

  useEffect(() => {
    let interval: any;

    async function checkStatus() {
      try {
        const data = await getJobStatus(jobId);
        setStatus(data.status);
        if (typeof data.progress === 'number' && (data.status === 'PROGRESS' || data.status === 'SUCCESS' || data.status === 'FAILURE')) {
          setProgress(data.progress);
        }
        if (data.message) {
          setMessage(data.message);
        } else if (data.error && (data.status === 'RETRY' || data.status === 'FAILURE')) {
          setMessage(String(data.error));
        } else if (data.status === 'RETRY') {
          setMessage('Retrying analysis after a transient error...');
        } else if (data.status === 'STARTED' || data.status === 'PENDING') {
          setMessage('Analysis job is queued/running...');
        }

        if (data.status === 'SUCCESS') {
          clearInterval(interval);
          if (onComplete) onComplete();
        } else if (data.status === 'FAILURE') {
          clearInterval(interval);
          if (onFailure) onFailure(data.message || 'Job failed');
        }
      } catch (err) {
        console.error("Failed to poll status", err);
      }
    }

    interval = setInterval(checkStatus, 5000);
    checkStatus();

    return () => clearInterval(interval);
  }, [jobId, onComplete, onFailure]);

  return (
    <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 p-6 rounded-2xl shadow-lg space-y-4 max-w-md w-full animate-in fade-in slide-in-from-bottom-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          {status === 'SUCCESS' ? (
            <div className="text-green-500"><CheckCircle2 size={24} /></div>
          ) : status === 'FAILURE' ? (
            <div className="text-red-500"><AlertCircle size={24} /></div>
          ) : (
            <div className="text-blue-500 animate-spin"><Loader2 size={24} /></div>
          )}
          <h3 className="font-bold text-gray-900 dark:text-white">
            {status === 'SUCCESS' ? 'Analysis Complete' : status === 'FAILURE' ? 'Analysis Failed' : 'Analyzing Data...'}
          </h3>
        </div>
        <span className="text-xs font-mono text-gray-400">#{jobId.slice(0, 8)}</span>
      </div>

      <div className="space-y-2">
        <div className="flex justify-between text-xs font-medium text-gray-500">
          <span>{message}</span>
          <span>{progress}%</span>
        </div>
        <div className="h-2 w-full bg-gray-100 dark:bg-gray-800 rounded-full overflow-hidden">
          <div 
            className={`h-full transition-all duration-500 ${status === 'FAILURE' ? 'bg-red-500' : 'bg-blue-500'}`}
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>
    </div>
  );
};
