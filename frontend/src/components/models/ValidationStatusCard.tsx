'use client';

import React, { useState, useEffect } from 'react';
import { ValidationResult } from '@/types/validation';
import { validationService } from '@/services/validation.service';
import { AlertTriangle, CheckCircle, XCircle, Loader2, ExternalLink } from 'lucide-react';

const ValidationStatusCard: React.FC = () => {
  const [report, setReport] = useState<ValidationResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [noReports, setNoReports] = useState(false);

  useEffect(() => {
    const fetchReport = async () => {
      try {
        const data = await validationService.getLatestReport();
        if ('status' in data && data.status === 'no_reports') {
          setNoReports(true);
        } else {
          setReport(data as ValidationResult);
        }
      } catch (error) {
        console.error('Failed to fetch validation report', error);
      } finally {
        setLoading(false);
      }
    };

    fetchReport();
  }, []);

  if (loading) {
    return (
      <div className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-800 p-6 flex justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
      </div>
    );
  }

  if (noReports) {
    return (
      <div className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-800 p-6">
        <div className="flex items-center gap-3 text-gray-500 dark:text-gray-400">
          <CheckCircle className="h-5 w-5" />
          <span className="font-medium">No validation reports available yet.</span>
        </div>
        <p className="mt-2 text-sm text-gray-400 dark:text-gray-500">Reports are generated during training and inference.</p>
      </div>
    );
  }

  if (!report) return null;

  const getStatusIcon = () => {
    if (report.passed) return <CheckCircle className="h-6 w-6 text-green-500" />;
    if (report.severity === 'critical') return <XCircle className="h-6 w-6 text-red-500" />;
    return <AlertTriangle className="h-6 w-6 text-amber-500" />;
  };

  const getStatusColor = () => {
    if (report.passed) return 'border-green-200 bg-green-50 dark:border-green-900/30 dark:bg-green-900/10';
    if (report.severity === 'critical') return 'border-red-200 bg-red-50 dark:border-red-900/30 dark:bg-red-900/10';
    return 'border-amber-200 bg-amber-50 dark:border-amber-900/30 dark:bg-amber-900/10';
  };

  return (
    <div className={`rounded-lg border p-6 mb-6 ${getStatusColor()}`}>
      <div className="flex items-start justify-between">
        <div className="flex items-start gap-4">
          <div className="mt-1">{getStatusIcon()}</div>
          <div>
            <h3 className="text-lg font-bold text-gray-900 dark:text-white">
              Latest Data Validation: {report.passed ? 'Passed' : report.severity === 'critical' ? 'Critical Failure' : 'Warnings Detected'}
            </h3>
            <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
              Suite: <span className="font-mono">{report.suite_name}</span> • 
              Run on {new Date(report.timestamp).toLocaleString()}
            </p>
            
            {report.failures.length > 0 && (
              <div className="mt-4 space-y-2">
                <p className="text-sm font-semibold text-gray-700 dark:text-gray-300">Recent Issues:</p>
                <ul className="text-xs space-y-1">
                  {report.failures.slice(0, 3).map((f, i) => (
                    <li key={i} className="flex items-start gap-2 text-red-700 dark:text-red-400">
                      <span>•</span>
                      <span>{f}</span>
                    </li>
                  ))}
                  {report.failures.length > 3 && (
                    <li className="text-gray-500 dark:text-gray-500 italic">...and {report.failures.length - 3} more</li>
                  )}
                </ul>
              </div>
            )}
          </div>
        </div>
        <button 
          className="text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 dark:hover:text-indigo-300 text-sm font-medium flex items-center gap-1"
          onClick={() => alert('Full report details available in MLflow Artifacts')}
        >
          Full Report <ExternalLink className="h-3 w-3" />
        </button>
      </div>
    </div>
  );
};

export default ValidationStatusCard;
