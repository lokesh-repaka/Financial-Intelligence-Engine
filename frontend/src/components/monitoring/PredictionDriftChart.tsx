'use client';

import React from 'react';
import { TrendingUp, AlertTriangle, CheckCircle2 } from 'lucide-react';

interface PredictionDriftChartProps {
  prediction_drift_score: number;
}

const PredictionDriftChart: React.FC<PredictionDriftChartProps> = ({ prediction_drift_score }) => {
  const isDrifted = prediction_drift_score > 0.2;
  const percentage = Math.min(100, prediction_drift_score * 100);

  return (
    <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-800 shadow-sm p-6 flex flex-col h-full">
      <div className="flex items-center gap-2 mb-6">
        <TrendingUp size={18} className="text-indigo-500" />
        <h3 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Prediction Drift</h3>
      </div>

      <div className="flex-1 flex flex-col items-center justify-center space-y-6">
        {/* Gauge-like visualization */}
        <div className="relative w-40 h-40">
          <svg className="w-full h-full transform -rotate-90">
            <circle
              cx="80"
              cy="80"
              r="70"
              fill="transparent"
              stroke="currentColor"
              strokeWidth="8"
              className="text-gray-100 dark:text-gray-800"
            />
            <circle
              cx="80"
              cy="80"
              r="70"
              fill="transparent"
              stroke="currentColor"
              strokeWidth="8"
              strokeDasharray={440}
              strokeDashoffset={440 - (percentage / 100) * 440}
              strokeLinecap="round"
              className={`transition-all duration-1000 ${isDrifted ? 'text-red-500' : 'text-indigo-500'}`}
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className={`text-3xl font-black ${isDrifted ? 'text-red-600' : 'text-gray-900 dark:text-white'}`}>
              {prediction_drift_score.toFixed(3)}
            </span>
            <span className="text-[10px] font-bold text-gray-400 uppercase tracking-widest mt-1">Drift Index</span>
          </div>
        </div>

        <div className={`w-full p-4 rounded-xl flex items-center gap-3 ${
          isDrifted ? 'bg-red-50 dark:bg-red-900/20 border border-red-100 dark:border-red-900/30' : 
          'bg-green-50 dark:bg-green-900/20 border border-green-100 dark:border-green-900/30'
        }`}>
          {isDrifted ? (
            <AlertTriangle className="h-5 w-5 text-red-500" />
          ) : (
            <CheckCircle2 className="h-5 w-5 text-green-500" />
          )}
          <div>
            <p className={`text-xs font-bold ${isDrifted ? 'text-red-700 dark:text-red-400' : 'text-green-700 dark:text-green-400'}`}>
              {isDrifted ? 'Model Retraining Recommended' : 'Model Output Stable'}
            </p>
            <p className="text-[10px] text-gray-500 dark:text-gray-400 font-medium mt-0.5">
              {isDrifted 
                ? 'Threshold (0.200) exceeded. Prediction distribution has shifted.' 
                : 'Prediction distribution matches the training baseline.'}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PredictionDriftChart;
