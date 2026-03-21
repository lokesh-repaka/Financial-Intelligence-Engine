"use client";

import React from 'react';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface AgentLogItem {
  step_type: string;
  content: string;
  created_at: string;
}

interface AgentThoughtTrailProps {
  thoughts: AgentLogItem[];
  defaultExpanded?: boolean;
}

export const AgentThoughtTrail: React.FC<AgentThoughtTrailProps> = ({ thoughts, defaultExpanded = false }) => {
  const [isExpanded, setIsExpanded] = React.useState(defaultExpanded);

  if (thoughts.length === 0) return null;

  return (
    <div className="bg-transparent border border-[#1e293b] rounded-xl overflow-hidden shadow-sm">
      <button 
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full px-6 py-4 flex items-center justify-between hover:bg-[#0f172a] transition-colors border-b border-[#1e293b]"
      >
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-full bg-blue-900/30 flex items-center justify-center border border-blue-500/30">
            <span className="text-blue-400 text-[10px] font-bold">AI</span>
          </div>
          <h3 className="text-sm font-bold text-gray-200 uppercase tracking-widest">
            Agent Reasoning Trace
          </h3>
        </div>
        <span className="text-xs text-gray-400">
          {isExpanded ? 'Hide' : 'Show'} details ({thoughts.length} steps)
        </span>
      </button>

      {isExpanded && (
        <div className="px-6 pb-6 pt-4 bg-[#0B1120]">
          <div className="space-y-4">
            {thoughts.map((log, idx) => (
              <div key={idx} className="flex gap-4">
                <div className="flex flex-col items-center">
                  <div className={cn(
                    "w-2 h-2 rounded-full mt-1.5",
                    log.step_type === 'action' ? 'bg-blue-500' : 
                    log.step_type === 'observation' ? 'bg-purple-500' : 'bg-gray-400'
                  )} />
                  {idx < thoughts.length - 1 && <div className="w-px flex-1 bg-[#1e293b] my-1" />}
                </div>
                <div className="flex-1 pb-4">
                  <div className="flex items-center gap-2 mb-2">
                    <span className={cn(
                      "text-[9px] font-bold px-1.5 py-0.5 rounded uppercase tracking-wider",
                      log.step_type === 'action' ? 'bg-blue-900/30 text-blue-400 border border-blue-500/20' : 
                      log.step_type === 'observation' ? 'bg-purple-900/30 text-purple-400 border border-purple-500/20' : 
                      'bg-gray-800 text-gray-400'
                    )}>
                      {log.step_type}
                    </span>
                    <span className="text-[10px] text-gray-500 font-medium">
                      {new Date(log.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                  <p className="text-sm text-gray-300 font-mono break-all bg-[#0f172a]/50 p-2 rounded-md border border-[#1e293b]/50">
                    {log.content}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
