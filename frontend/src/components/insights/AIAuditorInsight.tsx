import React from 'react';
import { Bot, Sparkles, TrendingUp, AlertTriangle } from 'lucide-react';
import { InsightsMetrics, SignalContribution } from '@/types/insights';

interface AIAuditorInsightProps {
  metrics: InsightsMetrics | null;
  contribution: SignalContribution | null;
}

export const AIAuditorInsight: React.FC<AIAuditorInsightProps> = ({ metrics, contribution }) => {
  if (!metrics || !contribution) return null;

  // Generate dynamic text based on real metrics
  const dominantModel = 
    contribution.ml_pct > Math.max(contribution.rule_pct, contribution.stat_pct) ? 'Deep Learning & ML Models' :
    contribution.rule_pct > contribution.stat_pct ? 'Rule Policies' : 'Statistical Signatures';

  const anomalyCount = metrics.total_anomalies || 0;
  const confidence = Math.round((metrics.avg_confidence || 0) * 100);

  return (
    <div className="relative overflow-hidden bg-gradient-to-r from-indigo-900 to-blue-900 rounded-3xl p-8 text-white shadow-xl shadow-indigo-900/20">
      
      {/* Decorative Background Elements */}
      <div className="absolute top-0 right-0 p-12 opacity-10 pointer-events-none">
        <Bot size={200} />
      </div>
      <div className="absolute -bottom-24 -left-24 w-64 h-64 bg-blue-500 rounded-full blur-3xl opacity-20 pointer-events-none"></div>
      <div className="absolute -top-24 right-1/4 w-64 h-64 bg-indigo-500 rounded-full blur-3xl opacity-30 pointer-events-none"></div>

      <div className="relative z-10 flex flex-col md:flex-row gap-8 items-start md:items-center">
        
        {/* Auditor Avatar */}
        <div className="shrink-0 relative">
          <div className="w-16 h-16 bg-white/10 backdrop-blur-md border border-white/20 rounded-2xl flex items-center justify-center">
            <Sparkles size={32} className="text-blue-300" />
          </div>
          <div className="absolute -bottom-2 -right-2 w-6 h-6 bg-green-400 rounded-full border-2 border-indigo-900 flex items-center justify-center">
            <div className="w-2 h-2 bg-white rounded-full animate-pulse"></div>
          </div>
        </div>

        {/* Narrative */}
        <div className="flex-1 space-y-3">
          <h2 className="text-2xl font-bold tracking-tight flex items-center gap-3">
            AI Auditor Executive Summary
          </h2>
          <p className="text-indigo-100 text-lg leading-relaxed max-w-4xl">
            I have analyzed <span className="text-white font-bold">{metrics.total_processed.toLocaleString()}</span> transactions this cycle. 
            Currently, <span className="bg-red-500/20 text-red-200 px-2 py-0.5 rounded font-mono font-bold">{anomalyCount}</span> anomalies require your attention. 
            The system is operating at <strong className="text-green-300">{confidence}% confidence</strong>, 
            driven primarily by <strong>{dominantModel}</strong> detecting shifted baseline spending behaviors and policy violations.
          </p>
        </div>
        
        {/* Quick Stats side panel */}
        <div className="shrink-0 flex flex-row md:flex-col gap-4 bg-white/5 p-4 rounded-2xl border border-white/10 backdrop-blur-sm">
          <div className="flex items-center gap-3">
            <TrendingUp size={18} className="text-blue-300" />
            <div>
              <p className="text-xs text-indigo-200 font-medium uppercase tracking-wider">Detection Rate</p>
              <p className="text-lg font-bold">{metrics.anomaly_rate_pct}%</p>
            </div>
          </div>
          <div className="w-full h-px bg-white/10 hidden md:block"></div>
          <div className="flex items-center gap-3">
            <AlertTriangle size={18} className="text-amber-300" />
            <div>
              <p className="text-xs text-indigo-200 font-medium uppercase tracking-wider">False Positive Risk</p>
              <p className="text-lg font-bold">{metrics.false_positive_risk_pct}%</p>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
};
