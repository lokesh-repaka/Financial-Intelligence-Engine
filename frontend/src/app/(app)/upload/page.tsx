"use client";

import React, { useState } from 'react';
import { uploadCsv } from '@/services/upload.service';
import { UploadResponse } from '@/types/upload';
import { RiskBadge } from '@/components/anomalies/RiskBadge';
import { CheckCircle2, AlertCircle, Upload, FileText, ArrowRight } from 'lucide-react';
import Link from 'next/link';

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [result, setResult] = useState<UploadResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
      setError(null);
      setResult(null);
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    setIsUploading(true);
    setError(null);
    try {
      const data = await uploadCsv(file);
      setResult(data);
    } catch (err: any) {
      setError(err.message || 'Upload failed. Please check your CSV format.');
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <main className="p-8 max-w-4xl mx-auto space-y-8">
      <header>
        <h1 className="text-3xl font-bold">Data Ingestion</h1>
        <p className="text-gray-500">Upload your financial transactions. Our Agentic AI will automatically map your columns.</p>
      </header>

      {!result ? (
        <div className="bg-white dark:bg-gray-900 border-2 border-dashed border-gray-200 dark:border-gray-800 rounded-2xl p-12 flex flex-col items-center justify-center text-center space-y-4">
          <div className="w-16 h-16 bg-blue-50 dark:bg-blue-900/20 rounded-full flex items-center justify-center text-blue-500">
            <Upload size={32} />
          </div>
          <div>
            <p className="text-lg font-medium">Click to upload or drag and drop</p>
            <p className="text-sm text-gray-400">CSV files only (max 50MB)</p>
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
            className="cursor-pointer bg-blue-600 hover:bg-blue-700 text-white px-6 py-2 rounded-lg font-medium transition-colors"
          >
            {file ? file.name : 'Select File'}
          </label>

          {file && (
            <button 
              onClick={handleUpload}
              disabled={isUploading}
              className="mt-4 flex items-center gap-2 text-blue-500 font-semibold disabled:opacity-50"
            >
              {isUploading ? 'Agent Mapping Schema...' : 'Start Ingestion'}
              {!isUploading && <ArrowRight size={18} />}
            </button>
          )}

          {error && (
            <div className="mt-4 p-3 bg-red-50 dark:bg-red-900/20 text-red-600 rounded-lg flex items-center gap-2 text-sm">
              <AlertCircle size={16} />
              {error}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-6">
          <div className="bg-green-50 dark:bg-green-900/20 border border-green-100 dark:border-green-800 p-6 rounded-2xl flex items-center gap-4">
            <div className="text-green-500"><CheckCircle2 size={48} /></div>
            <div>
              <h2 className="text-xl font-bold text-green-800 dark:text-green-400">Ingestion Successful</h2>
              <p className="text-green-700 dark:text-green-500 text-sm">
                Successfully processed <strong>{result.row_count}</strong> rows. Our Agent mapped <strong>{Object.keys(result.column_mapping).length}</strong> columns.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl p-6">
              <h3 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-4 flex items-center gap-2">
                <FileText size={16} /> AI Column Mapping
              </h3>
              <div className="space-y-2">
                {Object.entries(result.column_mapping).map(([csv, std]) => (
                  <div key={csv} className="flex justify-between text-sm py-2 border-b border-gray-50 dark:border-gray-800 last:border-0">
                    <span className="text-gray-500 font-mono">{csv}</span>
                    <span className="text-blue-500 font-bold">→ {std}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl p-6 flex flex-col justify-between">
              <div>
                <h3 className="text-sm font-semibold text-gray-400 uppercase tracking-wider mb-4">Pipeline Status</h3>
                <div className="space-y-4">
                  <div className="flex justify-between items-center">
                    <span className="text-sm">Validation</span>
                    <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded">Passed</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-sm">Feature Engineering</span>
                    <span className="text-xs bg-blue-100 text-blue-700 px-2 py-0.5 rounded italic">In Progress</span>
                  </div>
                </div>
              </div>
              <Link 
                href="/dashboard"
                className="mt-8 bg-gray-900 dark:bg-white dark:text-black text-white text-center py-3 rounded-xl font-bold hover:opacity-90 transition-opacity"
              >
                Go to Dashboard
              </Link>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
