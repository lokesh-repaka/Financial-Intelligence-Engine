"use client";

import React from 'react';
import { useUpload } from '@/contexts/UploadContext';
import { DataPreviewTable } from '@/components/upload/DataPreviewTable';
import { 
  ArrowLeft, 
  Save, 
  Loader2,
  AlertCircle
} from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';

export default function EditUploadPage() {
  const {
    report,
    handleEdit,
    isProcessing,
  } = useUpload();
  const router = useRouter();

  if (!report) {
    return (
      <main className="container mx-auto py-20 px-4 text-center">
        <div className="bg-white dark:bg-gray-900 p-12 rounded-3xl border border-gray-200 dark:border-gray-800 max-w-lg mx-auto shadow-xl">
            <AlertCircle size={48} className="text-amber-500 mx-auto mb-4" />
            <h2 className="text-2xl font-bold mb-4">No active upload session</h2>
            <p className="text-gray-500 mb-8">Please upload a file first to edit its content.</p>
            <Link 
                href="/upload"
                className="inline-flex items-center gap-2 bg-indigo-600 text-white px-8 py-3 rounded-xl font-bold hover:bg-indigo-700 transition-all shadow-lg shadow-indigo-500/20"
            >
                Go to Upload
            </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="container mx-auto py-8 px-4 max-w-7xl">
      <header className="mb-8 flex items-center justify-between">
        <div className="flex items-center gap-4">
            <button 
                onClick={() => router.back()}
                className="p-2 mr-2 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-full transition-colors"
            >
                <ArrowLeft size={24} />
            </button>
            <div>
                <h1 className="text-3xl font-extrabold tracking-tight text-gray-900 dark:text-white">
                    Edit Transactions
                </h1>
                <p className="text-gray-500 dark:text-gray-400 font-medium">
                    Modify transaction details before running analysis.
                </p>
            </div>
        </div>

        <button 
            onClick={() => router.push('/upload')}
            className="bg-indigo-600 text-white px-8 py-3 rounded-xl font-bold hover:bg-indigo-700 transition-all flex items-center gap-2 shadow-lg shadow-indigo-500/20"
        >
            <Save size={18} />
            Save Changes
        </button>
      </header>

      <div className="animate-in fade-in slide-in-from-bottom-2 duration-300">
        <DataPreviewTable 
          rows={report.preview_rows} 
          onEdit={handleEdit} 
          title="Editable Transactions Preview"
        />
      </div>
    </main>
  );
}
