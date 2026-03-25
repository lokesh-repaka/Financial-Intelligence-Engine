import React, { useState } from 'react';
import { ChevronDown, ChevronUp, AlertTriangle, XCircle, CheckCircle2 } from 'lucide-react';

interface RowListProps {
  title: string;
  icon: any;
  iconColor: string;
  rows: Record<string, any>[];
  count: number;
  description: string;
  children?: React.ReactNode;
}

const RowList = ({ title, icon: Icon, iconColor, rows, count, description, children }: RowListProps) => {
  const [isOpen, setIsOpen] = useState(false);

  if (count === 0) return null;

  return (
    <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-200 dark:border-gray-800 shadow-sm overflow-hidden mb-4">
      <button 
        onClick={() => setIsOpen(!isOpen)}
        className="w-full px-6 py-4 flex items-center justify-between hover:bg-gray-50/50 dark:hover:bg-gray-800/50 transition-colors text-left"
      >
        <div className="flex items-center gap-3">
          <div className={`p-2 rounded-lg ${iconColor} bg-opacity-10`}>
            <Icon size={20} className={iconColor.replace('bg-', 'text-')} />
          </div>
          <div>
            <h3 className="font-bold text-sm text-gray-900 dark:text-white flex items-center gap-2">
              {title}
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-gray-100 dark:bg-gray-800 text-gray-500 border border-gray-200 dark:border-gray-700">
                {count} rows
              </span>
            </h3>
            <p className="text-xs text-gray-500 dark:text-gray-400">{description}</p>
          </div>
        </div>
        {isOpen ? <ChevronUp size={20} className="text-gray-400" /> : <ChevronDown size={20} className="text-gray-400" />}
      </button>

      {isOpen && (
        <div className="border-t border-gray-100 dark:border-gray-800">
          {children}
          <div className="overflow-x-auto max-h-[300px]">
            <table className="w-full text-left text-[11px]">
              <thead className="sticky top-0 bg-gray-50 dark:bg-gray-800 text-gray-500 font-bold uppercase tracking-tight z-10">
                <tr>
                  <th className="px-4 py-2">Row</th>
                  <th className="px-4 py-2">Transaction ID</th>
                  <th className="px-4 py-2">Amount</th>
                  <th className="px-4 py-2">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                {rows.map((row, idx) => (
                  <tr key={idx} className="hover:bg-gray-50/30 dark:hover:bg-gray-800/10">
                    <td className="px-4 py-2 text-gray-400">#{idx + 1}</td>
                    <td className="px-4 py-2 font-medium text-gray-700 dark:text-gray-300">{String(row.transaction_id || 'N/A')}</td>
                    <td className="px-4 py-2 text-gray-700 dark:text-gray-300">${String(row.amount || '0')}</td>
                    <td className="px-4 py-2">
                      <span className="text-red-500 dark:text-red-400 font-medium">
                        {String(row._exclusion_reason || row._flag_reason || 'Unknown issue')}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};

export const FlaggedRowsPanel = ({ 
    rows, 
    count, 
    include, 
    onToggle 
}: { 
    rows: any[], 
    count: number, 
    include: boolean, 
    onToggle: (val: boolean) => void 
}) => {
  return (
    <RowList 
      title="Flagged Transactions" 
      icon={AlertTriangle} 
      iconColor="bg-amber-500"
      rows={rows}
      count={count}
      description="Potentially problematic rows (outliers, duplicates) that require your attention."
    >
      <div className="px-6 py-3 bg-amber-50/30 dark:bg-amber-900/10 flex items-center justify-between border-b border-gray-100 dark:border-gray-800">
        <div className="text-[11px] font-medium text-amber-700 dark:text-amber-400">
          Would you like to include these {count} rows in the final import?
        </div>
        <div className="flex bg-white dark:bg-gray-800 p-0.5 rounded-lg border border-gray-200 dark:border-gray-700 shadow-sm">
          <button 
            onClick={() => onToggle(true)}
            className={`px-3 py-1 text-[10px] font-bold rounded-md transition-all ${include ? 'bg-amber-500 text-white shadow-sm' : 'text-gray-400 hover:text-gray-600'}`}
          >
            INCLUDE
          </button>
          <button 
            onClick={() => onToggle(false)}
            className={`px-3 py-1 text-[10px] font-bold rounded-md transition-all ${!include ? 'bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300' : 'text-gray-400 hover:text-gray-600'}`}
          >
            SKIP
          </button>
        </div>
      </div>
    </RowList>
  );
};

export const ExcludedRowsPanel = ({ rows, count }: { rows: any[], count: number }) => {
  return (
    <RowList 
      title="Excluded Transactions" 
      icon={XCircle} 
      iconColor="bg-red-500"
      rows={rows}
      count={count}
      description="Rows with critical errors (missing IDs, unparseable amounts) that cannot be imported."
    />
  );
};
