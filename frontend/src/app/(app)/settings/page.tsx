"use client";

import React, { useState, useEffect } from 'react';
import { getThresholds, updateThresholds } from '@/services/config.service';
import { TenantConfig } from '@/types/config';
import { Save, AlertCircle, CheckCircle2, Sliders, Shield, DollarSign } from 'lucide-react';
import { toast, Toaster } from 'react-hot-toast';

export default function SettingsPage() {
  const [config, setConfig] = useState<TenantConfig | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    async function loadConfig() {
      try {
        const data = await getThresholds();
        setConfig(data);
      } catch (err) {
        toast.error("Failed to load configuration");
      } finally {
        setIsLoading(false);
      }
    }
    loadConfig();
  }, []);

  const handleSave = async () => {
    if (!config) return;
    
    // Validation: Weights must sum to 1.0
    const rw = config.risk_weights;
    const sum = rw.rule + rw.stat + rw.isolation_forest + rw.autoencoder + rw.lstm;
    if (Math.abs(sum - 1.0) > 0.001) {
      toast.error(`Weights must sum to 1.0 (current sum: ${sum.toFixed(2)})`);
      return;
    }

    if (config.risk_levels.high_min <= config.risk_levels.medium_min) {
      toast.error("High risk threshold must be greater than Medium risk threshold");
      return;
    }

    setIsSaving(true);
    try {
      await updateThresholds(config);
      toast.success("Settings saved successfully");
    } catch (err: any) {
      toast.error(err.message || "Failed to save settings");
    } finally {
      setIsSaving(false);
    }
  };

  if (isLoading) return <div className="p-8 text-center">Loading settings...</div>;
  if (!config) return <div className="p-8 text-center text-red-500">Failed to load settings.</div>;

  const rw = config.risk_weights;
  const weightSum = rw.rule + rw.stat + rw.isolation_forest + rw.autoencoder + rw.lstm;

  return (
    <main className="p-8 max-w-3xl mx-auto space-y-8 pb-20">
      <Toaster position="top-right" />
      <header>
        <h1 className="text-3xl font-bold">System Settings</h1>
        <p className="text-gray-500 font-medium">Configure risk thresholds, engine weights, and materiality filters.</p>
      </header>

      <section className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl overflow-hidden shadow-sm">
        <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center gap-2">
          <DollarSign size={18} className="text-blue-500" />
          <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Materiality Filter</h2>
        </div>
        <div className="p-6 space-y-4">
          <p className="text-sm text-gray-500">
            Anomalies below this transaction amount will be suppressed from the dashboard and marked as low risk.
          </p>
          <div className="flex items-center gap-4">
            <div className="relative flex-1 max-w-xs">
              <span className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400">$</span>
              <input 
                type="number" 
                value={config.materiality_threshold}
                onChange={(e) => setConfig({...config, materiality_threshold: parseFloat(e.target.value) || 0})}
                className="w-full pl-8 pr-4 py-2 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none transition-all"
              />
            </div>
            <span className="text-xs text-gray-400 italic">Recommended: $500.00</span>
          </div>
        </div>
      </section>

      <section className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl overflow-hidden shadow-sm">
        <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center gap-2">
          <Sliders size={18} className="text-purple-500" />
          <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Hybrid Risk Weights</h2>
        </div>
        <div className="p-6 space-y-6">
          <div className="grid grid-cols-2 md:grid-cols-3 gap-6">
            {[
              { label: 'Rule Engine', key: 'rule' },
              { label: 'Statistical', key: 'stat' },
              { label: 'Isolation Forest', key: 'isolation_forest' },
              { label: 'Autoencoder', key: 'autoencoder' },
              { label: 'LSTM Trend', key: 'lstm' }
            ].map((item) => (
              <div key={item.key} className="space-y-2">
                <label className="text-[10px] font-bold text-gray-500 uppercase tracking-tight">{item.label}</label>
                <input 
                  type="number" 
                  step="0.05"
                  min="0"
                  max="1"
                  value={config.risk_weights[item.key as keyof typeof config.risk_weights]}
                  onChange={(e) => setConfig({
                    ...config, 
                    risk_weights: {
                      ...config.risk_weights, 
                      [item.key]: parseFloat(e.target.value) || 0
                    }
                  })}
                  className="w-full px-4 py-2 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:ring-2 focus:ring-purple-500 outline-none transition-all text-sm"
                />
              </div>
            ))}
          </div>
          <div className={
            `text-xs font-medium px-3 py-2 rounded-lg flex items-center gap-2 ${
              Math.abs(weightSum - 1.0) < 0.001 ? 'bg-green-50 text-green-600' : 'bg-amber-50 text-amber-600'
            }`
          }>
            {Math.abs(weightSum - 1.0) < 0.001 ? <CheckCircle2 size={14}/> : <AlertCircle size={14}/>}
            Total Weight: {weightSum.toFixed(2)} / 1.00
          </div>
        </div>
      </section>

      <section className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl overflow-hidden shadow-sm">
        <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center gap-2">
          <Shield size={18} className="text-red-500" />
          <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Risk Thresholds</h2>
        </div>
        <div className="p-6 grid grid-cols-2 gap-8">
          <div className="space-y-2">
            <label className="text-xs font-semibold text-gray-500 uppercase">High Risk (Min Score)</label>
            <input 
              type="number" 
              value={config.risk_levels.high_min}
              onChange={(e) => setConfig({
                ...config, 
                risk_levels: { ...config.risk_levels, high_min: parseInt(e.target.value) || 0 }
              })}
              className="w-full px-4 py-2 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:ring-2 focus:ring-red-500 outline-none transition-all"
            />
          </div>
          <div className="space-y-2">
            <label className="text-xs font-semibold text-gray-500 uppercase">Medium Risk (Min Score)</label>
            <input 
              type="number" 
              value={config.risk_levels.medium_min}
              onChange={(e) => setConfig({
                ...config, 
                risk_levels: { ...config.risk_levels, medium_min: parseInt(e.target.value) || 0 }
              })}
              className="w-full px-4 py-2 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:ring-2 focus:ring-amber-500 outline-none transition-all"
            />
          </div>
        </div>
      </section>

      <div className="flex justify-end pt-4">
        <button 
          onClick={handleSave}
          disabled={isSaving}
          className="bg-blue-600 hover:bg-blue-700 text-white px-8 py-3 rounded-xl font-bold flex items-center gap-2 shadow-lg shadow-blue-500/20 transition-all disabled:opacity-50"
        >
          <Save size={20} />
          {isSaving ? 'Saving...' : 'Save Settings'}
        </button>
      </div>
    </main>
  );
}
