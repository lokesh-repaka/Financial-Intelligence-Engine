"use client";

import React, { useState, useEffect } from 'react';
import { useDashboard } from '@/hooks/useDashboard';
import { RiskOverviewCards } from '@/components/dashboard/RiskOverviewCards';
import { RiskTrendChart } from '@/components/dashboard/RiskTrendChart';
import { RiskDistributionChart } from '@/components/dashboard/RiskDistributionChart';
import { TopRiskyTable } from '@/components/dashboard/TopRiskyTable';
import { Play, Loader2 } from 'lucide-react';
import { triggerPipeline, getModelReadiness } from '@/services/pipeline.service';
import { PipelineProgress } from '@/components/dashboard/PipelineProgress';
import { ModelReadinessStatus } from '@/components/ai/ModelReadinessStatus';

export default function DashboardPage() {
  const { overview, distribution, topRisky, isLoading, error } = useDashboard();
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [isTriggering, setIsTriggering] = useState(false);
  const [riskMetric, setRiskMetric] = useState<'volume' | 'count'>('volume');
  const [modelStatus, setModelStatus] = useState<any>(null);
  const [loadingModels, setLoadingModels] = useState(true);
  
  // WebSocket Live Analysis State
  const [showLiveAnalysis, setShowLiveAnalysis] = useState(false);
  
  // Get tenant_id from localStorage
  const [tenantId, setTenantId] = useState<string | undefined>(undefined);
  useEffect(() => {
    if (typeof window !== 'undefined') {
      setTenantId(localStorage.getItem('tenant_id') || "00000000-0000-0000-0000-000000000000");
    }
    
    // Fetch model readiness
    const fetchReadiness = async () => {
      try {
        const status = await getModelReadiness();
        setModelStatus(status);
      } catch (err) {
        console.error('Failed to fetch model readiness:', err);
      } finally {
        setLoadingModels(false);
      }
    };
    
    fetchReadiness();
  }, []);

  const handleRunPipeline = React.useCallback(async () => {
    setIsTriggering(true);
    try {
      const data = await triggerPipeline();
      if (data && data.job_id) {
        setActiveJobId(data.job_id);
      }
    } catch (err) {
      console.error('Failed to trigger pipeline:', err);
    } finally {
      setIsTriggering(false);
    }
  }, []);

  const handlePipelineComplete = (result?: any) => {
    setActiveJobId(null);
    // If result contains model status updates, apply them
    if (result && result.models) {
      setModelStatus(result.models);
    }
    // Refresh dashboard data after a delay to allow DB consistency
    setTimeout(() => {
      window.location.reload();
    }, 1000);
  };

  const handlePipelineFailure = () => {
    setActiveJobId(null);
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-blue-500"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-8 text-red-500">
        Error loading dashboard: {error}
      </div>
    );
  }

  if (!overview) return null;

  const hAmt = Number(overview.high_risk_amount || 0);
  const mAmt = Number(overview.medium_risk_amount || 0);
  const lAmt = Number(overview.low_risk_amount || 0);

  const totalAnalyzedAmount = hAmt + mAmt + lAmt;
  const totalAnalyzedCount = (overview.high_risk_count || 0) + (overview.medium_risk_count || 0) + (overview.low_risk_count || 0);

  let highPct, mediumPct, lowPct;

  if (riskMetric === 'volume') {
    highPct = totalAnalyzedAmount > 0 ? (hAmt / totalAnalyzedAmount) * 100 : 0;
    mediumPct = totalAnalyzedAmount > 0 ? (mAmt / totalAnalyzedAmount) * 100 : 0;
    lowPct = totalAnalyzedAmount > 0 ? (lAmt / totalAnalyzedAmount) * 100 : 0;
  } else {
    highPct = totalAnalyzedCount > 0 ? (overview.high_risk_count / totalAnalyzedCount) * 100 : 0;
    mediumPct = totalAnalyzedCount > 0 ? (overview.medium_risk_count / totalAnalyzedCount) * 100 : 0;
    lowPct = totalAnalyzedCount > 0 ? (overview.low_risk_count / totalAnalyzedCount) * 100 : 0;
  }

  return (
    <main className="p-8 max-w-7xl mx-auto space-y-8 pb-20 relative">
      {/* Background Job Progress */}
      {activeJobId && (
        <div className="fixed bottom-8 right-8 z-50">
          <PipelineProgress 
            jobId={activeJobId} 
            onComplete={handlePipelineComplete}
            onFailure={handlePipelineFailure}
          />
        </div>
      )}

      <header className="flex justify-between items-end">
        <div className="space-y-4">
          <div>
            <h1 className="text-3xl font-bold text-gray-900 dark:text-white tracking-tight">Risk Intelligence Dashboard</h1>
            <p className="text-gray-500 dark:text-gray-400">Real-time financial anomaly monitoring</p>
          </div>
          <ModelReadinessStatus status={modelStatus} loading={loadingModels} />
        </div>
        <div className="flex items-center gap-3 pb-1">
          <button 
            onClick={handleRunPipeline}
            disabled={isTriggering || !!activeJobId}
            className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-4 py-2 rounded-xl font-bold transition-all shadow-lg shadow-blue-500/20"
          >
            {isTriggering ? <Loader2 size={18} className="animate-spin" /> : <Play size={18} />}
            Run Full Analysis
          </button>
          <div className="text-sm text-gray-400 font-mono text-right ml-4">
            Last updated:<br/>{new Date().toLocaleTimeString()}
          </div>
        </div>
      </header>

      {/* Exposure Ribbon */}
      <section className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 p-6 rounded-2xl shadow-sm space-y-4">
        <div className="flex justify-between items-center">
          <div className="space-y-1">
            <h3 className="text-xs font-black text-gray-400 uppercase tracking-[0.2em]">Risk Exposure Breakdown</h3>
            <div className="flex items-center gap-3">
              <p className="text-xs text-gray-500 italic">
                {riskMetric === 'volume' ? 'Financial volume weighted by risk category' : 'Transaction count weighted by risk category'}
              </p>
              <div className="flex bg-gray-100 dark:bg-gray-800 p-0.5 rounded-lg border border-gray-200 dark:border-gray-700 ml-2">
                <button 
                  onClick={() => setRiskMetric('volume')}
                  className={`px-2 py-1 text-[9px] font-black uppercase rounded-md transition-all ${riskMetric === 'volume' ? 'bg-white dark:bg-gray-700 shadow-sm text-blue-600' : 'text-gray-400'}`}
                >
                  By Value
                </button>
                <button 
                  onClick={() => setRiskMetric('count')}
                  className={`px-2 py-1 text-[9px] font-black uppercase rounded-md transition-all ${riskMetric === 'count' ? 'bg-white dark:bg-gray-700 shadow-sm text-blue-600' : 'text-gray-400'}`}
                >
                  By Count
                </button>
              </div>
            </div>
          </div>
          <div className="text-right">
            <div className="text-2xl font-black font-mono text-gray-900 dark:text-white">
              {riskMetric === 'volume' 
                ? `$${totalAnalyzedAmount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
                : totalAnalyzedCount.toLocaleString()
              }
            </div>
            <div className="text-[10px] font-bold text-gray-400 uppercase tracking-widest">
              {riskMetric === 'volume' ? 'Total Value Analyzed' : 'Total Transactions Analyzed'}
            </div>
          </div>
        </div>
        
        <div className="h-3 w-full flex rounded-full overflow-hidden bg-gray-100 dark:bg-gray-800 shadow-inner">
          <div style={{ width: `${highPct}%` }} className="bg-red-500 h-full transition-all duration-1000" title={`High Risk: ${highPct.toFixed(1)}%`} />
          <div style={{ width: `${mediumPct}%` }} className="bg-amber-500 h-full transition-all duration-1000" title={`Medium Risk: ${mediumPct.toFixed(1)}%`} />
          <div style={{ width: `${lowPct}%` }} className="bg-green-500 h-full transition-all duration-1000" title={`Low Risk: ${lowPct.toFixed(1)}%`} />
        </div>
        
        <div className="flex justify-between items-center pt-2">
          <div className="flex gap-6">
            <div className="flex flex-col gap-1">
              <div className="flex items-center gap-1.5 text-[10px] font-black text-red-500 uppercase tracking-wider">
                <div className="w-1.5 h-1.5 rounded-full bg-red-500" /> High Risk
              </div>
              <div className="text-xs font-bold font-mono pl-3">{highPct.toFixed(1)}%</div>
            </div>
            <div className="flex flex-col gap-1">
              <div className="flex items-center gap-1.5 text-[10px] font-black text-amber-500 uppercase tracking-wider">
                <div className="w-1.5 h-1.5 rounded-full bg-amber-500" /> Medium Risk
              </div>
              <div className="text-xs font-bold font-mono pl-3">{mediumPct.toFixed(1)}%</div>
            </div>
            <div className="flex flex-col gap-1">
              <div className="flex items-center gap-1.5 text-[10px] font-black text-green-500 uppercase tracking-wider">
                <div className="w-1.5 h-1.5 rounded-full bg-green-500" /> Low Risk
              </div>
              <div className="text-xs font-bold font-mono pl-3">{lowPct.toFixed(1)}%</div>
            </div>
          </div>
          
          <div className="text-[10px] font-bold text-gray-400 bg-gray-50 dark:bg-gray-800/50 px-3 py-1 rounded-full border border-gray-100 dark:border-gray-800">
            {overview.total_analyzed.toLocaleString()} TRANSACTIONS PROCESSED
          </div>
        </div>
      </section>

      <RiskOverviewCards 
        total={overview.total_transactions}
        high={overview.high_risk_count}
        medium={overview.medium_risk_count}
        low={overview.low_risk_count}
        highAmount={hAmt}
        mediumAmount={mAmt}
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <RiskTrendChart data={overview.risk_trend} />
        {distribution && <RiskDistributionChart data={distribution.histogram} />}
      </div>

      <div className="grid grid-cols-1 gap-8">
        <TopRiskyTable data={topRisky} title="Top Risky Entities (By Avg Score)" />
      </div>
    </main>
  );
}
