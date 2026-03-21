import React from 'react';
import { RiskBadge } from './RiskBadge';
import { ScoreBar } from './ScoreBar';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';
import { Info } from 'lucide-react';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface NarrativeCardProps {
  narrative: string;
  riskLevel: 'Low' | 'Medium' | 'High';
  confidence: number;
  toolsUsed: any; // Can be string[] or { primary: string[], supporting: string[], data_quality: string }
  ruleScore: number;
  statScore: number;
  mlScore: number;
  hybridScore: number;
}

export const NarrativeCard: React.FC<NarrativeCardProps> = ({
  narrative,
  riskLevel,
  confidence,
  toolsUsed,
  ruleScore,
  statScore,
  mlScore,
  hybridScore,
}) => {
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
      <div className="px-6 py-4 border-b border-inherit flex items-center justify-between bg-gray-50/50 dark:bg-gray-800/50">
        <div className="flex items-center gap-3">
          <RiskBadge level={riskLevel} />
          <span className="text-xl font-black text-gray-900 dark:text-white">
            {Math.round(hybridScore)}/100
          </span>
        </div>
        <div className="flex flex-col items-end">
          <div className="text-xs font-bold text-gray-500 dark:text-gray-400 uppercase tracking-widest">
            Confidence: {Math.round(confidence * 100)}%
          </div>
          {dataQuality !== "High" && (
            <span className="text-[10px] text-amber-500 font-bold italic">⚠ {dataQuality}</span>
          )}
        </div>
      </div>
      
      <div className="px-6 py-6 space-y-4">
        <div className="flex items-start gap-2 text-blue-500 mb-1">
          <Info size={16} className="mt-0.5" />
          <span className="text-[10px] font-bold uppercase tracking-widest">Grounded Analysis (Explained by LLM)</span>
        </div>
        <p className="text-gray-700 dark:text-gray-300 leading-relaxed text-lg font-medium">
          {narrative || "No narrative generated for this anomaly."}
        </p>
      </div>

      <div className="px-6 py-4 bg-gray-50/30 dark:bg-gray-800/30 border-t border-inherit grid grid-cols-1 md:grid-cols-2 gap-8">
        <div className="space-y-4">
          <ScoreBar label="Rule Engine" score={ruleScore / 100} color="bg-teal-400" />
          <ScoreBar label="Statistical" score={statScore / 100} color="bg-amber-500" />
          <ScoreBar label="ML Model (Behavioral)" score={mlScore / 100} color="bg-indigo-500" />
        </div>
        
        <div className="space-y-4">
          {isObjectTools ? (
            <>
              <div>
                <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-2">Primary Triggers</div>
                <div className="flex flex-wrap gap-1">
                  {primaryTools.map((tool: string) => (
                    <span key={tool} className="text-[10px] bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 px-2 py-0.5 rounded-full font-bold">
                      {tool}
                    </span>
                  ))}
                  {primaryTools.length === 0 && <span className="text-[10px] text-gray-400 italic font-medium">None</span>}
                </div>
              </div>
              <div>
                <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-2">Supporting Signals</div>
                <div className="flex flex-wrap gap-1">
                  {supportingTools.map((tool: string) => (
                    <span key={tool} className="text-[10px] bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 px-2 py-0.5 rounded-full font-bold">
                      {tool}
                    </span>
                  ))}
                  {supportingTools.length === 0 && <span className="text-[10px] text-gray-400 italic font-medium">None</span>}
                </div>
              </div>
            </>
          ) : (
            <div>
              <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-2">Models Utilized</div>
              <div className="flex flex-wrap gap-1">
                {(toolsUsed as string[] || []).map(tool => (
                  <span key={tool} className="text-[10px] bg-gray-100 dark:bg-gray-800 px-2 py-0.5 rounded-full text-gray-600 dark:text-gray-300 font-bold">
                    ✓ {tool.replace('_', ' ')}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
