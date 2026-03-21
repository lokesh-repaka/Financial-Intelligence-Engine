"use client";

import React, { useState, useEffect } from 'react';
import { getInsightsMetrics, getSignalContribution, getModelAgreement } from '@/services/insights.service';
import { getRiskDistribution } from '@/services/dashboard.service';
import { InsightsMetrics, SignalContribution, ModelAgreementStats } from '@/types/insights';
import { RiskDistribution } from '@/types/dashboard';
import { AIAuditorInsight } from '@/components/insights/AIAuditorInsight';
import { SignalContributionChart } from '@/components/insights/SignalContributionChart';
import { RiskDistributionChart } from '@/components/dashboard/RiskDistributionChart';

export default function InsightsPage() {
  const [metrics, setMetrics] = useState<InsightsMetrics | null>(null);
  const [contribution, setContribution] = useState<SignalContribution | null>(null);
  const [agreement, setAgreement] = useState<ModelAgreementStats | null>(null);
  const [distribution, setDistribution] = useState<RiskDistribution | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [m, c, a, d] = await Promise.all([
          getInsightsMetrics(),
          getSignalContribution(),
          getModelAgreement(),
          getRiskDistribution()
        ]);
        setMetrics(m);
        setContribution(c);
        setAgreement(a);
        setDistribution(d);
      } catch (err) {
        console.error("Failed to load insights", err);
      } finally {
        setIsLoading(false);
      }
    }
    loadData();
  }, []);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-indigo-500"></div>
      </div>
    );
  }

  return (
    <main className="p-8 max-w-7xl mx-auto space-y-8 animate-in fade-in duration-500">
      <header>
        <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">Model Insights</h1>
        <p className="text-gray-500 dark:text-gray-400 font-medium">System transparency, model consensus, and risk driver analysis.</p>
      </header>

      {/* Dynamic AI Summary Header */}
      <AIAuditorInsight metrics={metrics} contribution={contribution} />

      {/* Core Analytic Visualizations */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-8">
        <div className="h-full">
          {contribution && <SignalContributionChart data={contribution} />}
        </div>
        
        <div className="p-6 bg-white dark:bg-gray-900 rounded-2xl border border-gray-200 dark:border-gray-800 shadow-sm flex flex-col h-full">
           <h3 className="text-sm font-bold uppercase tracking-wider text-gray-500 mb-6">Aggregate Risk Score Distribution</h3>
           <div className="flex-1 min-h-[400px]">
             {distribution && <RiskDistributionChart data={distribution.histogram} />}
           </div>
        </div>
      </div>
    </main>
  );
}
