import React from 'react';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface MLBadgeProps {
  isAnomaly: boolean;
  confidence: number;
}

export const MLBadge: React.FC<MLBadgeProps> = ({ isAnomaly, confidence }) => {
  return (
    <div className={cn(
      "inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border",
      isAnomaly 
        ? "bg-red-100 text-red-800 border-red-200 dark:bg-red-900/30 dark:text-red-400 dark:border-red-800" 
        : "bg-gray-100 text-gray-800 border-gray-200 dark:bg-gray-800 dark:text-gray-400 dark:border-gray-700"
    )}>
      <span className={cn(
        "w-2 h-2 mr-1.5 rounded-full",
        isAnomaly ? "bg-red-500" : "bg-gray-400"
      )} />
      {isAnomaly ? 'ML Flagged' : 'ML Normal'}
      <span className="ml-1 opacity-60">({Math.round(confidence * 100)}%)</span>
    </div>
  );
};
