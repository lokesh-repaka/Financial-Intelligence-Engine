import React from 'react';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface ScoreBarProps {
  label: string;       // "Rule Score" | "Statistical Score" | "ML Score"
  score: number;       // 0.0 – 1.0
  color: string;       // Tailwind color class (e.g., 'bg-red-500')
}

export const ScoreBar: React.FC<ScoreBarProps> = ({ label, score, color }) => {
  const percentage = Math.min(Math.max(score * 100, 0), 100);
  
  return (
    <div className="flex flex-col gap-1 w-full">
      <div className="flex justify-between text-xs font-medium text-gray-700 dark:text-gray-300">
        <span>{label}</span>
        <span>{Math.round(percentage)}/100</span>
      </div>
      <div className="h-2 w-full bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
        <div 
          className={cn("h-full transition-all duration-500", color)}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
};
