"use client";

import React from 'react';
import { useUpload } from '@/contexts/UploadContext';
import { UploadStepper } from '@/components/upload/UploadStepper';
import { DataPreviewTable } from '@/components/upload/DataPreviewTable';
import { 
  Upload, 
  CheckCircle2, 
  AlertCircle, 
  ArrowRight, 
  Loader2, 
  Database,
  FileText,
  Search,
  Check,
  Zap,
  Edit3,
  Play
} from 'lucide-react';
import Link from 'next/link';

export default function UploadPage() {
  const {
    step,
    file,
    report,
    saveResult,
    isProcessing,
    selectFile,
    confirmAndSave,
    reset
  } = useUpload();

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      selectFile(e.target.files[0]);
    }
  };

  return (
    <main className="container mx-auto py-8 px-4 max-w-7xl">
      <header className="mb-12 text-center">
        <h1 className="text-4xl font-extrabold tracking-tight text-gray-900 dark:text-white mb-2">
          Data Ingestion
        </h1>
        <p className="text-gray-500 dark:text-gray-400 max-w-2xl mx-auto font-medium">
          Upload your financial transactions. Our Agentic AI automatically maps schemas, cleans data, and identifies anomalies.
        </p>
      </header>

      <UploadStepper currentStep={step} />

      {step === 1 && (
        <div className="max-w-2xl mx-auto">
          <div className="bg-white dark:bg-gray-900 border-2 border-dashed border-gray-200 dark:border-gray-800 rounded-3xl p-16 flex flex-col items-center justify-center text-center space-y-6 transition-all hover:border-indigo-300 dark:hover:border-indigo-700 group">
            <div className="w-20 h-20 bg-indigo-50 dark:bg-indigo-900/20 rounded-2xl flex items-center justify-center text-indigo-500 group-hover:scale-110 transition-transform duration-300">
              <Upload size={40} />
            </div>
            <div>
              <p className="text-xl font-bold text-gray-900 dark:text-white">Click to upload or drag and drop</p>
              <p className="text-sm text-gray-400 font-medium mt-1">Standard CSV files supported (max 50MB)</p>
            </div>
            
            <input 
              type="file" 
              accept=".csv" 
              className="hidden" 
              id="csv-upload"
              onChange={handleFileChange}
            />
            <label 
              htmlFor="csv-upload"
              className="cursor-pointer bg-indigo-600 hover:bg-indigo-700 text-white px-8 py-3 rounded-xl font-bold transition-all shadow-lg shadow-indigo-500/20 active:scale-95"
            >
              Select CSV File
            </label>
          </div>
          
          <div className="mt-8 grid grid-cols-3 gap-4">
            <div className="p-4 bg-gray-50 dark:bg-gray-800/50 rounded-2xl border border-gray-100 dark:border-gray-800">
                <div className="text-indigo-500 mb-2"><Zap size={18} /></div>
                <div className="text-[10px] font-bold uppercase tracking-widest text-gray-400">Phase 1</div>
                <div className="text-xs font-bold text-gray-700 dark:text-gray-300 mt-1">AI Schema Mapping</div>
            </div>
            <div className="p-4 bg-gray-50 dark:bg-gray-800/50 rounded-2xl border border-gray-100 dark:border-gray-800">
                <div className="text-emerald-500 mb-2"><Check size={18} /></div>
                <div className="text-[10px] font-bold uppercase tracking-widest text-gray-400">Phase 2</div>
                <div className="text-xs font-bold text-gray-700 dark:text-gray-300 mt-1">Data Preprocessing</div>
            </div>
            <div className="p-4 bg-gray-50 dark:bg-gray-800/50 rounded-2xl border border-gray-100 dark:border-gray-800">
                <div className="text-amber-500 mb-2"><Search size={18} /></div>
                <div className="text-[10px] font-bold uppercase tracking-widest text-gray-400">Phase 3</div>
                <div className="text-xs font-bold text-gray-700 dark:text-gray-300 mt-1">Outlier Detection</div>
            </div>
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="max-w-md mx-auto py-12 flex flex-col items-center justify-center text-center">
          <div className="relative mb-8">
            <div className="absolute inset-0 bg-indigo-500 rounded-full blur-2xl opacity-20 animate-pulse"></div>
            <Loader2 className="h-16 w-16 animate-spin text-indigo-600 relative" />
          </div>
          <h2 className="text-2xl font-bold text-gray-900 dark:text-white mb-2 italic">Agentic AI is Thinking...</h2>
          <p className="text-gray-500 dark:text-gray-400 font-medium">
            Mapping {file?.name} to standard financial schemas and running {report ? '8' : '...'} preprocessing steps.
          </p>
          <div className="mt-8 w-full bg-gray-100 dark:bg-gray-800 rounded-full h-1.5 overflow-hidden">
            <div className="bg-indigo-600 h-full animate-progress-indefinite w-1/3 rounded-full"></div>
          </div>
        </div>
      )}

      {step === 3 && report && (
        <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
             <StatCard title="Total Rows" value={report.original_row_count} icon={FileText} color="indigo" />
             <StatCard title="Valid & Ready" value={report.data_summary.valid_rows} icon={CheckCircle2} color="emerald" />
             <StatCard title="Flagged (Review)" value={report.data_summary.flagged_rows} icon={AlertCircle} color="amber" />
             <StatCard title="Excluded (Errors)" value={report.data_summary.excluded_rows} icon={XCircle} color="red" />
          </div>

          <div className="space-y-6">
            <div className="flex items-center justify-between p-4 bg-gray-50 dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl shadow-sm">
                <div className="flex items-center gap-6">
                  <div className="text-xs font-medium text-gray-500 dark:text-gray-400">
                    <span className="font-bold text-indigo-600">{report.data_summary.valid_rows}</span> transactions ready to confirm.
                  </div>
                </div>

                <div className="flex gap-4">
                    <Link 
                        href="/upload/edit"
                        className="bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-200 px-6 py-2.5 rounded-xl font-bold border border-gray-200 dark:border-gray-700 hover:bg-gray-50 transition-all flex items-center gap-2 shadow-sm"
                    >
                        <Edit3 size={16} />
                        Update
                    </Link>

                    <button 
                        onClick={confirmAndSave}
                        disabled={isProcessing || !report.can_proceed}
                        className="bg-indigo-600 text-white px-8 py-2.5 rounded-xl font-bold hover:bg-indigo-700 transition-all flex items-center gap-2 shadow-lg shadow-indigo-500/20 disabled:opacity-50"
                    >
                        {isProcessing ? <Loader2 className="animate-spin" size={16} /> : <CheckCircle2 size={16} />}
                        Complete
                    </button>
                </div>
            </div>

            <DataPreviewTable 
              rows={report.preview_rows} 
              readOnly={true}
              title="Review Transactions"
            />
          </div>
        </div>
      )}

      {step === 4 && saveResult && (
        <div className="max-w-2xl mx-auto py-12 animate-in zoom-in-95 duration-500">
          <div className="bg-white dark:bg-gray-900 rounded-3xl border border-gray-200 dark:border-gray-800 p-12 text-center shadow-2xl shadow-indigo-500/5">
            <div className="w-24 h-24 bg-emerald-100 dark:bg-emerald-900/30 text-emerald-600 rounded-full flex items-center justify-center mx-auto mb-8 animate-bounce-short">
              <CheckCircle2 size={48} />
            </div>
            <h2 className="text-3xl font-extrabold text-gray-900 dark:text-white mb-2">Ingestion Complete</h2>
            <p className="text-gray-500 dark:text-gray-400 font-medium mb-8">
              Successfully processed and saved <strong>{saveResult.row_count}</strong> transactions to your ledger.
            </p>
            
            <div className="grid grid-cols-2 gap-4 mb-10">
                <div className="p-4 rounded-2xl bg-gray-50 dark:bg-gray-800/50 border border-gray-100 dark:border-gray-800">
                    <div className="text-2xl font-bold text-gray-900 dark:text-white">{saveResult.row_count}</div>
                    <div className="text-[10px] font-bold text-gray-400 uppercase tracking-widest mt-1">Imported</div>
                </div>
                <div className="p-4 rounded-2xl bg-gray-50 dark:bg-gray-800/50 border border-gray-100 dark:border-gray-800">
                    <div className="text-2xl font-bold text-gray-900 dark:text-white">{saveResult.excluded_count}</div>
                    <div className="text-[10px] font-bold text-gray-400 uppercase tracking-widest mt-1">Filtered</div>
                </div>
            </div>

            <div className="flex flex-col sm:flex-row gap-4">
              <Link 
                href="/dashboard"
                className="flex-1 bg-gray-900 dark:bg-white dark:text-black text-white px-6 py-4 rounded-xl font-bold hover:opacity-90 transition-opacity flex items-center justify-center gap-2"
              >
                View Dashboard <ArrowRight size={18} />
              </Link>
              <button 
                onClick={reset}
                className="flex-1 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 border border-gray-200 dark:border-gray-700 px-6 py-4 rounded-xl font-bold hover:bg-gray-50 transition-all"
              >
                Upload Another File
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}

function StatCard({ title, value, icon: Icon, color }: { title: string, value: number, icon: any, color: string }) {
    const colors: any = {
        indigo: "text-indigo-600 bg-indigo-50 dark:bg-indigo-900/20 border-indigo-100 dark:border-indigo-900/30",
        emerald: "text-emerald-600 bg-emerald-50 dark:bg-emerald-900/20 border-emerald-100 dark:border-emerald-900/30",
        amber: "text-amber-600 bg-amber-50 dark:bg-amber-900/20 border-amber-100 dark:border-amber-900/30",
        red: "text-red-600 bg-red-50 dark:bg-red-900/20 border-red-100 dark:border-red-900/30"
    };

    return (
        <div className={`p-4 rounded-2xl border ${colors[color]} flex items-center gap-4`}>
            <div className="p-2 rounded-lg bg-white dark:bg-gray-900 shadow-sm">
                <Icon size={20} />
            </div>
            <div>
                <div className="text-lg font-bold">{value}</div>
                <div className="text-[10px] font-bold uppercase tracking-widest opacity-70">{title}</div>
            </div>
        </div>
    );
}

const XCircle = ({ size, className }: { size?: number, className?: string }) => (
    <svg 
        width={size} 
        height={size} 
        viewBox="0 0 24 24" 
        fill="none" 
        stroke="currentColor" 
        strokeWidth="2" 
        strokeLinecap="round" 
        strokeLinejoin="round" 
        className={className}
    >
        <circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/>
    </svg>
);
