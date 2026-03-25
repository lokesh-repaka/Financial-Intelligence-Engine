'use client';

import React, { useState, useEffect } from 'react';
import { TenantConfig } from '@/types/config';
import { getThresholds, updateThresholds } from '@/services/config.service';
import { Loader2, Save, RotateCcw, AlertCircle } from 'lucide-react';

export default function SystemConfigPage() {
  const [config, setConfig] = useState<TenantConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ type: 'success' | 'error', text: string } | null>(null);

  useEffect(() => {
    fetchConfig();
  }, []);

  const fetchConfig = async () => {
    setLoading(true);
    try {
      const data = await getThresholds();
      setConfig(data);
    } catch (error) {
      console.error('Failed to fetch config', error);
      setMessage({ type: 'error', text: 'Failed to load system configuration.' });
    } finally {
      setLoading(false);
    }
  };

  const handleWeightChange = (key: keyof TenantConfig['risk_weights'], value: number) => {
    if (!config) return;
    setConfig({
      ...config,
      risk_weights: {
        ...config.risk_weights,
        [key]: value
      }
    });
  };

  const handleLevelChange = (key: keyof TenantConfig['risk_levels'], value: number) => {
    if (!config) return;
    setConfig({
      ...config,
      risk_levels: {
        ...config.risk_levels,
        [key]: value
      }
    });
  };

  const handleSave = async () => {
    if (!config) return;
    setSaving(true);
    setMessage(null);
    try {
      await updateThresholds(config);
      setMessage({ type: 'success', text: 'Configuration updated successfully.' });
    } catch (error) {
      setMessage({ type: 'error', text: 'Failed to update configuration.' });
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[400px]">
        <Loader2 className="h-12 w-12 animate-spin text-indigo-600 mb-4" />
        <p className="text-gray-500 dark:text-gray-400">Loading configuration...</p>
      </div>
    );
  }

  if (!config) return null;

  return (
    <div className="container mx-auto py-8 px-4 max-w-4xl">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">System Configuration</h1>
          <p className="text-gray-500 dark:text-gray-400 mt-1">
            Fine-tune engine weights, risk levels, and materiality thresholds.
          </p>
        </div>
        <div className="flex gap-3">
          <button 
            onClick={fetchConfig}
            className="inline-flex items-center px-4 py-2 border border-gray-300 dark:border-gray-700 shadow-sm text-sm font-medium rounded-md text-gray-700 dark:text-gray-200 bg-white dark:bg-gray-800 hover:bg-gray-50 dark:hover:bg-gray-700"
          >
            <RotateCcw className="mr-2 h-4 w-4" />
            Reset
          </button>
          <button 
            onClick={handleSave}
            disabled={saving}
            className="inline-flex items-center px-4 py-2 border border-transparent shadow-sm text-sm font-medium rounded-md text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
          >
            {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />}
            Save Changes
          </button>
        </div>
      </div>

      {message && (
        <div className={`p-4 rounded-md mb-6 flex items-center gap-3 ${
          message.type === 'success' ? 'bg-green-50 text-green-800 dark:bg-green-900/20 dark:text-green-400 border border-green-200 dark:border-green-800' : 'bg-red-50 text-red-800 dark:bg-red-900/20 dark:text-red-400 border border-red-200 dark:border-red-800'
        }`}>
          <AlertCircle className="h-5 w-5" />
          <p className="text-sm font-medium">{message.text}</p>
        </div>
      )}

      <div className="grid grid-cols-1 gap-8">
        {/* Materiality Threshold */}
        <section className="bg-white dark:bg-gray-900 p-6 rounded-lg border border-gray-200 dark:border-gray-800 shadow-sm">
          <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-4">Business Policy</h2>
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Materiality Threshold ($)
            </label>
            <div className="flex items-center gap-4">
              <input 
                type="number"
                value={config.materiality_threshold}
                onChange={(e) => setConfig({...config, materiality_threshold: parseFloat(e.target.value)})}
                className="block w-full rounded-md border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-white shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm p-2 border"
              />
              <p className="text-xs text-gray-500 dark:text-gray-400 w-64">
                Anomalies below this amount will be automatically marked as "Low Risk".
              </p>
            </div>
          </div>
        </section>

        {/* Engine Weights */}
        <section className="bg-white dark:bg-gray-900 p-6 rounded-lg border border-gray-200 dark:border-gray-800 shadow-sm">
          <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-4">Engine Weights (Hybrid Scoring)</h2>
          <p className="text-sm text-gray-500 dark:text-gray-400 mb-6">
            Adjust the contribution of each detection engine to the final hybrid risk score.
          </p>
          
          <div className="space-y-6">
            {[
              { id: 'rule', label: 'Rule Engine', description: 'Hard policy violations and deterministic checks.' },
              { id: 'stat', label: 'Statistical Engine', description: 'Z-score and standard deviation analysis.' },
              { id: 'isolation_forest', label: 'Isolation Forest', description: 'Unsupervised ML for global outlier detection.' },
              { id: 'autoencoder', label: 'Autoencoder', description: 'Deep learning for subtle behavioral reconstruction errors.' },
              { id: 'lstm', label: 'LSTM Forecaster', description: 'Time-series prediction for trend-based anomalies.' },
            ].map((engine) => (
              <div key={engine.id}>
                <div className="flex justify-between mb-2">
                  <label className="text-sm font-medium text-gray-700 dark:text-gray-300">{engine.label}</label>
                  <span className="text-sm font-bold text-indigo-600 dark:text-indigo-400">
                    {(config.risk_weights[engine.id as keyof typeof config.risk_weights] * 100).toFixed(0)}%
                  </span>
                </div>
                <input 
                  type="range"
                  min="0"
                  max="1"
                  step="0.05"
                  value={config.risk_weights[engine.id as keyof typeof config.risk_weights]}
                  onChange={(e) => handleWeightChange(engine.id as any, parseFloat(e.target.value))}
                  className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer dark:bg-gray-700 accent-indigo-600"
                />
                <p className="text-xs text-gray-400 mt-1">{engine.description}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Risk Levels */}
        <section className="bg-white dark:bg-gray-900 p-6 rounded-lg border border-gray-200 dark:border-gray-800 shadow-sm">
          <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-4">Risk Level Thresholds</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                High Risk Min Score (0-100)
              </label>
              <input 
                type="number"
                value={config.risk_levels.high_min}
                onChange={(e) => handleLevelChange('high_min', parseFloat(e.target.value))}
                className="block w-full rounded-md border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-white shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm p-2 border"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Medium Risk Min Score (0-100)
              </label>
              <input 
                type="number"
                value={config.risk_levels.medium_min}
                onChange={(e) => handleLevelChange('medium_min', parseFloat(e.target.value))}
                className="block w-full rounded-md border-gray-300 dark:border-gray-700 dark:bg-gray-800 dark:text-white shadow-sm focus:border-indigo-500 focus:ring-indigo-500 sm:text-sm p-2 border"
              />
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
