"use client";

import React, { useState, useEffect } from 'react';
import { getThresholds, updateThresholds } from '@/services/config.service';
import { TenantConfig } from '@/types/config';
import { Save, AlertCircle, CheckCircle2, Sliders, Shield, DollarSign, Book, ChevronRight, FileText } from 'lucide-react';
import { toast, Toaster } from 'react-hot-toast';
import Link from 'next/link';

export default function SettingsPage() {
  const [config, setConfig] = useState<any | null>(null); // Using any because we added new weights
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
    const sum = Object.values(rw).reduce((a: any, b: any) => a + b, 0) as number;
    if (Math.abs(sum - 1.0) > 0.05) { // Allow some slack for multi-tool
      toast.error(`Weights should ideally sum to 1.0 (current sum: ${sum.toFixed(2)})`);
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

  if (isLoading) return <div className="p-8 text-center animate-pulse text-gray-400">Loading settings...</div>;
  if (!config) return <div className="p-8 text-center text-red-500">Failed to load settings.</div>;

  const rw = config.risk_weights;
  const weightSum = Object.values(rw).reduce((a: any, b: any) => a + b, 0) as number;

  return (
    <main className="p-8 max-w-3xl mx-auto space-y-8 pb-32">
      <Toaster position="top-right" />
      <header>
        <h1 className="text-3xl font-black tracking-tight italic uppercase">System <span className="text-blue-600">Settings</span></h1>
        <p className="text-gray-500 font-medium mt-1">Configure risk thresholds, multi-agent weights, and materiality filters.</p>
      </header>

      <section className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl overflow-hidden shadow-sm">
        <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center gap-2">
          <DollarSign size={18} className="text-blue-500" />
          <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Materiality Filter</h2>
        </div>
        <div className="p-6 space-y-4">
          <p className="text-sm text-gray-500 font-medium">
            Anomalies below this transaction amount will be suppressed from the dashboard and marked as low risk.
          </p>
          <div className="flex items-center gap-4">
            <div className="relative flex-1 max-w-xs">
              <span className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 font-bold">$</span>
              <input 
                type="number" 
                value={config.materiality_threshold}
                onChange={(e) => setConfig({...config, materiality_threshold: parseFloat(e.target.value) || 0})}
                className="w-full pl-8 pr-4 py-3 bg-gray-50 dark:bg-gray-800 border-none rounded-xl focus:ring-2 focus:ring-blue-500 outline-none transition-all font-bold"
              />
            </div>
            <span className="text-xs text-gray-400 italic">Recommended: $500.00</span>
          </div>
        </div>
      </section>

      <section className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl overflow-hidden shadow-sm">
        <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center gap-2">
          <Sliders size={18} className="text-purple-500" />
          <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Multi-Agent Weights</h2>
        </div>
        <div className="p-6 space-y-6">
          <div className="grid grid-cols-2 md:grid-cols-3 gap-6">
            {[
              { label: 'Rule Engine', key: 'rule' },
              { label: 'Statistical', key: 'stat' },
              { label: 'Isolation Forest', key: 'isolation_forest' },
              { label: 'Autoencoder', key: 'autoencoder' },
              { label: 'LSTM Trend', key: 'lstm' },
              { label: 'Prophet Trend', key: 'prophet' },
              { label: 'K-Means Peer', key: 'kmeans' },
              { label: 'Duplicate Check', key: 'duplicate' }
            ].map((item) => (
              <div key={item.key} className="space-y-2">
                <label className="text-[10px] font-black text-gray-400 uppercase tracking-tighter">{item.label}</label>
                <input 
                  type="number" 
                  step="0.05"
                  min="0"
                  max="1"
                  value={config.risk_weights[item.key] || 0}
                  onChange={(e) => setConfig({
                    ...config, 
                    risk_weights: {
                      ...config.risk_weights, 
                      [item.key]: parseFloat(e.target.value) || 0
                    }
                  })}
                  className="w-full px-4 py-2 bg-gray-50 dark:bg-gray-800 border-none rounded-xl focus:ring-2 focus:ring-purple-500 outline-none transition-all text-sm font-bold"
                />
              </div>
            ))}
          </div>
          <div className={
            `text-xs font-bold px-4 py-3 rounded-xl flex items-center gap-2 ${
              Math.abs(weightSum - 1.0) < 0.05 ? 'bg-green-50 text-green-600 dark:bg-green-900/20' : 'bg-amber-50 text-amber-600 dark:bg-amber-900/20'
            }`
          }>
            {Math.abs(weightSum - 1.0) < 0.05 ? <CheckCircle2 size={14}/> : <AlertCircle size={14}/>}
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
            <label className="text-xs font-black text-gray-400 uppercase tracking-tighter">High Risk (Min Score)</label>
            <input 
              type="number" 
              value={config.risk_levels.high_min}
              onChange={(e) => setConfig({
                ...config, 
                risk_levels: { ...config.risk_levels, high_min: parseInt(e.target.value) || 0 }
              })}
              className="w-full px-4 py-3 bg-gray-50 dark:bg-gray-800 border-none rounded-xl focus:ring-2 focus:ring-red-500 outline-none transition-all font-bold"
            />
          </div>
          <div className="space-y-2">
            <label className="text-xs font-black text-gray-400 uppercase tracking-tighter">Medium Risk (Min Score)</label>
            <input 
              type="number" 
              value={config.risk_levels.medium_min}
              onChange={(e) => setConfig({
                ...config, 
                risk_levels: { ...config.risk_levels, medium_min: parseInt(e.target.value) || 0 }
              })}
              className="w-full px-4 py-3 bg-gray-50 dark:bg-gray-800 border-none rounded-xl focus:ring-2 focus:ring-amber-500 outline-none transition-all font-bold"
            />
          </div>
        </div>
      </section>

      <div className="flex justify-end pt-4">
        <button 
          onClick={handleSave}
          disabled={isSaving}
          className="bg-blue-600 hover:bg-blue-700 text-white px-10 py-4 rounded-2xl font-black uppercase text-xs tracking-widest flex items-center gap-3 shadow-xl shadow-blue-500/30 transition-all disabled:opacity-50"
        >
          <Save size={18} />
          {isSaving ? 'Saving...' : 'Persist Settings'}
        </button>
      </div>
    </main>
  );
}
