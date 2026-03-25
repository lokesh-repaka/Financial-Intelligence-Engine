import React, { useState } from 'react';
import { RiskBadge } from './RiskBadge';
import { ScoreBar } from './ScoreBar';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';
import { Info, CheckCircle, XCircle, FileText, Lightbulb, ChevronDown, ChevronUp } from 'lucide-react';
import { feedbackService, FeedbackType } from '../../services/feedback.service';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface NarrativeCardProps {
  anomalyId: string;
  narrative: string;
  riskLevel: 'Low' | 'Medium' | 'High';
  confidence: number;
  confidenceBreakdown?: {
    agreement: number;
    precision_weight: number;
    evidence: number;
    history: number;
  };
  toolsUsed: any;
  ruleScore: number;
  statScore: number;
  mlScore: number;
  hybridScore: number;
  evidenceRefs?: Array<{ title: string; text: string; similarity: number }>;
  remediation?: string;
}

export const NarrativeCard: React.FC<NarrativeCardProps> = ({
  anomalyId,
  narrative,
  riskLevel,
  confidence,
  confidenceBreakdown,
  toolsUsed,
  ruleScore,
  statScore,
  mlScore,
  hybridScore,
  evidenceRefs = [],
  remediation,
}) => {
  const [feedbackStatus, setFeedbackStatus] = useState<'idle' | 'submitting' | 'done'>('idle');
  const [showBreakdown, setShowBreakdown] = useState(false);

  const handleFeedback = async (type: FeedbackType) => {
    setFeedbackStatus('submitting');
    try {
      await feedbackService.submitFeedback({
        anomaly_id: anomalyId,
        feedback_type: type,
      });
      setFeedbackStatus('done');
    } catch (err) {
      console.error("Feedback failed", err);
      setFeedbackStatus('idle');
    }
  };

  const borders = {
    Low: "border-green-200 dark:border-green-900/50",
    Medium: "border-amber-200 dark:border-amber-900/50",
    High: "border-red-200 dark:border-red-900/50",
  };

  const isObjectTools = toolsUsed && typeof toolsUsed === 'object' && !Array.isArray(toolsUsed);
  const primaryTools = isObjectTools ? toolsUsed.primary : toolsUsed;
  const supportingTools = isObjectTools ? toolsUsed.supporting : [];
  const dataQuality = isObjectTools ? toolsUsed.data_quality : "Standard";

  return (
    <div className={cn(
      "rounded-2xl border bg-white dark:bg-gray-900 overflow-hidden shadow-sm",
      borders[riskLevel]
    )}>
      {/* Header with Feedback */}
      <div className="px-6 py-4 border-b border-inherit flex items-center justify-between bg-gray-50/50 dark:bg-gray-800/50">
        <div className="flex items-center gap-3">
          <RiskBadge level={riskLevel} />
          <span className="text-xl font-black text-gray-900 dark:text-white">
            {Math.round(hybridScore)}/100
          </span>
        </div>
        
        <div className="flex items-center gap-4">
          {feedbackStatus === 'done' ? (
            <span className="text-xs font-bold text-green-500 flex items-center gap-1 uppercase tracking-wider">
              <CheckCircle size={14} /> Feedback Recorded
            </span>
          ) : (
            <div className="flex items-center gap-2">
              <button 
                onClick={() => handleFeedback('true_positive')}
                disabled={feedbackStatus === 'submitting'}
                className="p-1.5 rounded-lg hover:bg-green-100 dark:hover:bg-green-900/30 text-gray-400 hover:text-green-600 transition-colors"
                title="Confirm Anomaly"
              >
                <CheckCircle size={20} />
              </button>
              <button 
                onClick={() => handleFeedback('false_positive')}
                disabled={feedbackStatus === 'submitting'}
                className="p-1.5 rounded-lg hover:bg-red-100 dark:hover:bg-red-900/30 text-gray-400 hover:text-red-600 transition-colors"
                title="Mark as False Positive"
              >
                <XCircle size={20} />
              </button>
            </div>
          )}
          
          <div className="h-8 w-px bg-gray-200 dark:bg-gray-700 mx-2" />
          
          <div className="flex flex-col items-end cursor-pointer" onClick={() => setShowBreakdown(!showBreakdown)}>
            <div className="text-xs font-bold text-gray-500 dark:text-gray-400 uppercase tracking-widest flex items-center gap-1">
              Confidence: {Math.round(confidence * 100)}%
              {showBreakdown ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            </div>
            {dataQuality !== "High" && (
              <span className="text-[10px] text-amber-500 font-bold italic">⚠ {dataQuality}</span>
            )}
          </div>
        </div>
      </div>

      {/* Confidence Breakdown Drawer */}
      {showBreakdown && confidenceBreakdown && (
        <div className="px-6 py-4 bg-blue-50/50 dark:bg-blue-900/10 border-b border-inherit grid grid-cols-2 md:grid-cols-4 gap-4 animate-in slide-in-from-top duration-200">
          <div className="space-y-1">
            <div className="text-[10px] font-bold text-blue-600 dark:text-blue-400 uppercase">Consensus</div>
            <div className="h-1.5 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
              <div className="h-full bg-blue-500" style={{ width: `${confidenceBreakdown.agreement * 100}%` }} />
            </div>
          </div>
          <div className="space-y-1">
            <div className="text-[10px] font-bold text-blue-600 dark:text-blue-400 uppercase">Model Precision</div>
            <div className="h-1.5 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
              <div className="h-full bg-blue-500" style={{ width: `${confidenceBreakdown.precision_weight * 100}%` }} />
            </div>
          </div>
          <div className="space-y-1">
            <div className="text-[10px] font-bold text-blue-600 dark:text-blue-400 uppercase">RAG Evidence</div>
            <div className="h-1.5 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
              <div className="h-full bg-blue-500" style={{ width: `${confidenceBreakdown.evidence * 100}%` }} />
            </div>
          </div>
          <div className="space-y-1">
            <div className="text-[10px] font-bold text-blue-600 dark:text-blue-400 uppercase">Data Quality</div>
            <div className="h-1.5 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
              <div className="h-full bg-blue-500" style={{ width: `${confidenceBreakdown.history * 100}%` }} />
            </div>
          </div>
        </div>
      )}
      
      {/* Narrative */}
      <div className="px-6 py-6 space-y-4">
        <div className="flex items-start gap-2 text-blue-500 mb-1">
          <Info size={16} className="mt-0.5" />
          <span className="text-[10px] font-bold uppercase tracking-widest">Grounded Analysis</span>
        </div>
        <p className="text-gray-700 dark:text-gray-300 leading-relaxed text-lg font-medium">
          {narrative || "No narrative generated for this anomaly."}
        </p>
      </div>

      {/* Dual RAG Section (Evidence & Remediation) */}
      {(evidenceRefs.length > 0 || remediation) && (
        <div className="px-6 py-6 border-t border-inherit bg-gray-50/20 dark:bg-gray-800/10 grid grid-cols-1 md:grid-cols-2 gap-8">
          {/* Fact RAG */}
          {evidenceRefs.length > 0 && (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-emerald-500">
                <FileText size={16} />
                <span className="text-[10px] font-bold uppercase tracking-widest">Contract Evidence (Fact RAG)</span>
              </div>
              <div className="space-y-2">
                {evidenceRefs.map((ref, idx) => (
                  <div key={idx} className="p-3 rounded-lg bg-white dark:bg-gray-800 border border-emerald-100 dark:border-emerald-900/30 text-xs">
                    <div className="font-bold text-emerald-600 dark:text-emerald-400 mb-1">{ref.title}</div>
                    <p className="text-gray-600 dark:text-gray-400 line-clamp-3 italic">"{ref.text}"</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Solver RAG */}
          {remediation && (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-purple-500">
                <Lightbulb size={16} />
                <span className="text-[10px] font-bold uppercase tracking-widest">Remediation Plan (Solver RAG)</span>
              </div>
              <div className="p-4 rounded-xl bg-purple-50 dark:bg-purple-900/10 border border-purple-100 dark:border-purple-900/30">
                <p className="text-xs text-purple-900 dark:text-purple-300 whitespace-pre-wrap leading-relaxed">
                  {remediation}
                </p>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Legacy Scores */}
      <div className="px-6 py-4 bg-gray-50/30 dark:bg-gray-800/30 border-t border-inherit grid grid-cols-1 md:grid-cols-2 gap-8">
        <div className="space-y-4">
          <ScoreBar label="Policy Rules" score={ruleScore / 100} color="bg-teal-400" />
          <ScoreBar label="Statistical" score={statScore / 100} color="bg-amber-500" />
          <ScoreBar label="Advanced ML" score={mlScore / 100} color="bg-indigo-500" />
        </div>
        
        <div className="space-y-4">
          <div>
            <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-2">Multi-Agent Triggers</div>
            <div className="flex flex-wrap gap-1">
              {primaryTools.map((tool: string) => (
                <span key={tool} className="text-[10px] bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 px-2 py-0.5 rounded-full font-bold">
                  {tool}
                </span>
              ))}
              {supportingTools.map((tool: string) => (
                <span key={tool} className="text-[10px] bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 px-2 py-0.5 rounded-full font-bold">
                  {tool}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
