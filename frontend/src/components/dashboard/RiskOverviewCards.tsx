import React from 'react';
import { RiskBadge } from '../anomalies/RiskBadge';

interface RiskCardProps {
  label: string;
  value: number;
  amount?: number;
  level: 'Low' | 'Medium' | 'High' | 'Total';
}

const RiskCard: React.FC<RiskCardProps> = ({ label, value, amount, level }) => {
  const borderColors = {
    Total: "border-gray-200 dark:border-gray-800",
    Low: "border-green-200 dark:border-green-900/50",
    Medium: "border-amber-200 dark:border-amber-900/50",
    High: "border-red-200 dark:border-red-900/50",
  };

  return (
    <div className={`p-4 rounded-xl border bg-white dark:bg-gray-900 shadow-sm ${borderColors[level]}`}>
      <div className="text-sm font-medium text-gray-500 dark:text-gray-400">{label}</div>
      <div className="mt-1 flex items-baseline justify-between">
        <div className="text-2xl font-bold text-gray-900 dark:text-white">
          {value.toLocaleString()}
        </div>
        {level !== 'Total' && <RiskBadge level={level as any} />}
      </div>
      {amount !== undefined && amount > 0 && (
        <div className="mt-1 text-sm text-gray-500 dark:text-gray-400">
          ${amount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
        </div>
      )}
    </div>
  );
};

interface RiskOverviewCardsProps {
  total: number;
  high: number;
  medium: number;
  low: number;
  highAmount: number;
  mediumAmount: number;
}

export const RiskOverviewCards: React.FC<RiskOverviewCardsProps> = ({ 
  total, high, medium, low, highAmount, mediumAmount 
}) => {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      <RiskCard label="Total Transactions" value={total} level="Total" />
      <RiskCard label="High Risk" value={high} amount={highAmount} level="High" />
      <RiskCard label="Medium Risk" value={medium} amount={mediumAmount} level="Medium" />
      <RiskCard label="Low Risk" value={low} level="Low" />
    </div>
  );
};
