import React, { useState } from 'react';
import { Edit2, Check, X, AlertCircle } from 'lucide-react';

interface DataPreviewTableProps {
  rows: Record<string, any>[];
  onEdit?: (rowIndex: number, field: string, newValue: any) => void;
  title?: string;
  readOnly?: boolean;
}

export const DataPreviewTable = ({ rows, onEdit, title = "Valid Transactions Preview", readOnly = false }: DataPreviewTableProps) => {
  const [editingCell, setEditingCell] = useState<{ row: number; field: string } | null>(null);
  const [editValue, setEditValue] = useState<string>("");

  const columns = ["transaction_id", "amount", "date", "user_id", "account_id", "vendor_id", "transaction_type"];

  const startEdit = (row: number, field: string, val: any) => {
    if (readOnly) return;
    setEditingCell({ row, field });
    setEditValue(String(val ?? ""));
  };

  const saveEdit = () => {
    if (editingCell && onEdit) {
      onEdit(editingCell.row, editingCell.field, editValue);
      setEditingCell(null);
    }
  };

  if (rows.length === 0) return null;

  return (
    <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-200 dark:border-gray-800 shadow-sm overflow-hidden mb-8 w-full">
      <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center justify-between">
        <h2 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300 flex items-center gap-2">
          {title}
          <span className="text-[10px] font-medium bg-indigo-50 text-indigo-600 px-2 py-0.5 rounded-full border border-indigo-100">
            {rows.length} rows shown
          </span>
        </h2>
        {!readOnly && <div className="text-[10px] text-gray-400 font-medium">Click any cell to edit</div>}
      </div>
      
      <div className="overflow-x-auto">
        <table className="min-w-full text-left text-xs">
          <thead>
            <tr className="bg-gray-50/50 dark:bg-gray-800/30 text-gray-500 font-bold uppercase tracking-tighter">
              <th className="px-4 py-3 border-r border-gray-100/50">#</th>
              {columns.map(col => (
                <th key={col} className="px-6 py-3 capitalize whitespace-nowrap">{col.replace('_', ' ')}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
            {rows.map((row, idx) => (
              <tr key={idx} className="hover:bg-gray-50/50 dark:hover:bg-gray-800/20 transition-colors">
                <td className="px-4 py-3 bg-gray-50/30 dark:bg-gray-800/10 font-mono text-gray-400 border-r border-gray-100/50">{idx + 1}</td>
                {columns.map(col => {
                  const isEditing = editingCell?.row === idx && editingCell?.field === col;
                  const val = row[col];
                  
                  return (
                    <td 
                      key={col} 
                      className={`px-6 py-4 transition-all ${!readOnly ? 'cursor-pointer group' : ''} ${isEditing ? 'bg-indigo-50/50 dark:bg-indigo-900/20' : ''}`}
                      onClick={() => !isEditing && startEdit(idx, col, val)}
                    >
                      {isEditing ? (
                        <div className="flex items-center gap-1" onClick={e => e.stopPropagation()}>
                          <input 
                            autoFocus
                            className="bg-white dark:bg-gray-800 border border-indigo-300 dark:border-indigo-700 rounded px-1 py-0.5 w-full outline-none focus:ring-2 focus:ring-indigo-500 min-w-[80px]"
                            value={editValue}
                            onChange={e => setEditValue(e.target.value)}
                            onKeyDown={e => {
                                if (e.key === 'Enter') saveEdit();
                                if (e.key === 'Escape') setEditingCell(null);
                            }}
                          />
                          <button onClick={saveEdit} className="text-emerald-600 hover:text-emerald-700">
                            <Check size={14} />
                          </button>
                        </div>
                      ) : (
                        <div className="flex items-center justify-between min-h-[1.5rem]">
                          <span className={val === null || val === "UNKNOWN" ? "text-gray-300" : "text-gray-700 dark:text-gray-300"}>
                            {val === null ? 'null' : String(val)}
                          </span>
                          {!readOnly && <Edit2 size={10} className="text-gray-300 opacity-0 group-hover:opacity-100 transition-opacity ml-2 shrink-0" />}
                        </div>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
