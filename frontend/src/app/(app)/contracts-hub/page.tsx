"use client";

import React, { useState, useEffect, useCallback } from 'react';
import { apiPostForm } from '@/services/api';
import api from '@/services/api';
import { toast, Toaster } from 'react-hot-toast';
import { 
  FileText, Plus, Search, Upload, CheckCircle2, 
  Calendar, Building2, X, BookOpen, Sparkles,
  ArrowRight, Clock, Shield
} from 'lucide-react';

interface ContractItem {
  id: string;
  title: string;
  vendor_id?: string;
  created_at: string;
}

export default function ContractsPage() {
  const [contracts, setContracts] = useState<ContractItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isUploading, setIsUploading] = useState(false);
  const [showForm, setShowForm] = useState(false);

  // Form State
  const [title, setTitle] = useState('');
  const [vendorId, setVendorId] = useState('');
  const [rawText, setRawText] = useState('');

  const fetchContracts = useCallback(async () => {
    setIsLoading(true);
    try {
      const response = await api.get('/contracts');
      setContracts(response.data || []);
    } catch (err) {
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchContracts();
  }, [fetchContracts]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !rawText.trim()) {
      toast.error('Please fill in the document name and content.');
      return;
    }

    setIsUploading(true);
    const formData = new FormData();
    formData.append('title', title.trim());
    formData.append('raw_text', rawText.trim());
    if (vendorId.trim()) {
      formData.append('vendor_id', vendorId.trim());
    }

    try {
      await api.post('/contracts/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      toast.success('Document uploaded & indexed by AI!');
      setTitle('');
      setVendorId('');
      setRawText('');
      setShowForm(false);
      fetchContracts();
    } catch (err: any) {
      const msg = err?.detail || err?.message || 'Failed to upload document';
      toast.error(msg);
      console.error('Upload error:', err);
    } finally {
      setIsUploading(false);
    }
  };

  const wordCount = rawText.trim().split(/\s+/).filter(Boolean).length;

  return (
    <main className="min-h-screen bg-gray-50 dark:bg-black">
      <Toaster position="top-right" />

      {/* ── Hero Header ─────────────────────────────────────── */}
      <div className="bg-white dark:bg-gray-900 border-b border-gray-200 dark:border-gray-800">
        <div className="max-w-5xl mx-auto px-8 py-8">
          <div className="flex items-start justify-between">
            <div className="flex items-center gap-4">
              <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-emerald-400 to-teal-600 flex items-center justify-center shadow-lg shadow-emerald-500/20">
                <BookOpen className="text-white" size={22} />
              </div>
              <div>
                <h1 className="text-2xl font-bold tracking-tight text-gray-900 dark:text-white">
                  Contract Library
                </h1>
                <p className="text-sm text-gray-500 dark:text-gray-400 mt-0.5">
                  Upload vendor agreements and contracts. The AI will search these documents when investigating anomalies.
                </p>
              </div>
            </div>
            
            {!showForm && (
              <button
                id="btn-add-document"
                onClick={() => setShowForm(true)}
                className="flex items-center gap-2 px-5 py-2.5 bg-emerald-500 hover:bg-emerald-600 text-white text-sm font-semibold rounded-xl shadow-lg shadow-emerald-500/20 hover:shadow-emerald-500/30 transition-all duration-200"
              >
                <Plus size={18} />
                Add Document
              </button>
            )}
          </div>

          {/* Quick Stats */}
          <div className="flex items-center gap-6 mt-6">
            <div className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400">
              <FileText size={15} className="text-emerald-500" />
              <span><strong className="text-gray-900 dark:text-white">{contracts.length}</strong> documents indexed</span>
            </div>
            <div className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400">
              <Shield size={15} className="text-emerald-500" />
              <span>AI-powered search active</span>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-5xl mx-auto px-8 py-8">

        {/* ── Upload Form (Slide-down) ────────────────────────── */}
        {showForm && (
          <div className="mb-8 bg-white dark:bg-gray-900 border border-emerald-200 dark:border-emerald-800/50 rounded-2xl shadow-lg shadow-emerald-500/5 overflow-hidden animate-in slide-in-from-top duration-300">
            {/* Form Header */}
            <div className="flex items-center justify-between px-6 py-4 bg-emerald-50 dark:bg-emerald-900/20 border-b border-emerald-100 dark:border-emerald-800/30">
              <div className="flex items-center gap-3">
                <Upload size={18} className="text-emerald-600 dark:text-emerald-400" />
                <h2 className="font-semibold text-emerald-900 dark:text-emerald-300">Upload New Document</h2>
              </div>
              <button 
                onClick={() => setShowForm(false)}
                className="p-1 hover:bg-emerald-100 dark:hover:bg-emerald-800/30 rounded-lg transition-colors"
              >
                <X size={18} className="text-emerald-600 dark:text-emerald-400" />
              </button>
            </div>

            {/* Form Body */}
            <form onSubmit={handleUpload} className="p-6 space-y-5">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                {/* Document Name */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1.5">
                    Document Name <span className="text-red-400">*</span>
                  </label>
                  <input
                    id="input-doc-title"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. AWS Service Agreement 2024"
                    className="w-full bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500 outline-none transition-all"
                  />
                </div>

                {/* Vendor */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1.5">
                    Vendor Name <span className="text-gray-400 font-normal">(optional)</span>
                  </label>
                  <input
                    id="input-vendor"
                    value={vendorId}
                    onChange={(e) => setVendorId(e.target.value)}
                    placeholder="e.g. Amazon Web Services"
                    className="w-full bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500 outline-none transition-all"
                  />
                </div>
              </div>

              {/* Content */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-sm font-medium text-gray-700 dark:text-gray-300">
                    Contract Content <span className="text-red-400">*</span>
                  </label>
                  {rawText && (
                    <span className="text-xs text-gray-400">{wordCount} words</span>
                  )}
                </div>
                <textarea
                  id="input-content"
                  value={rawText}
                  onChange={(e) => setRawText(e.target.value)}
                  placeholder="Paste your contract text, billing terms, SLA clauses, or any reference document here...&#10;&#10;Tip: The more text you include, the better the AI can find relevant evidence during anomaly investigations."
                  rows={10}
                  className="w-full bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl px-4 py-3 text-sm focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500 outline-none transition-all resize-none leading-relaxed"
                />
              </div>

              {/* How it works hint */}
              <div className="flex items-start gap-3 p-4 bg-blue-50 dark:bg-blue-900/10 rounded-xl border border-blue-100 dark:border-blue-800/30">
                <Sparkles size={18} className="text-blue-500 shrink-0 mt-0.5" />
                <p className="text-xs text-blue-700 dark:text-blue-400 leading-relaxed">
                  <strong>How it works:</strong> When you upload a document, the AI creates a semantic index of the content. 
                  During anomaly investigations, the AI will automatically search this index to find relevant contract clauses, 
                  billing terms, or SLA references to support its findings.
                </p>
              </div>

              {/* Actions */}
              <div className="flex items-center justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowForm(false)}
                  className="px-5 py-2.5 text-sm font-medium text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200 transition-colors"
                >
                  Cancel
                </button>
                <button
                  id="btn-submit-document"
                  type="submit"
                  disabled={isUploading || !title.trim() || !rawText.trim()}
                  className="flex items-center gap-2 px-6 py-2.5 bg-emerald-500 hover:bg-emerald-600 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-semibold rounded-xl shadow-lg shadow-emerald-500/20 transition-all duration-200"
                >
                  {isUploading ? (
                    <>
                      <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                      Indexing with AI...
                    </>
                  ) : (
                    <>
                      <Upload size={16} />
                      Upload & Index
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        )}

        {/* ── Document List ────────────────────────────────────── */}
        {isLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {[1, 2, 3].map(i => (
              <div key={i} className="h-36 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl animate-pulse" />
            ))}
          </div>
        ) : contracts.length === 0 ? (
          /* Empty State */
          <div className="text-center py-20">
            <div className="w-20 h-20 mx-auto rounded-3xl bg-gray-100 dark:bg-gray-800 flex items-center justify-center mb-6">
              <BookOpen size={32} className="text-gray-300 dark:text-gray-600" />
            </div>
            <h3 className="text-lg font-semibold text-gray-700 dark:text-gray-300 mb-2">
              No documents yet
            </h3>
            <p className="text-sm text-gray-400 dark:text-gray-500 max-w-md mx-auto mb-6">
              Upload your vendor contracts, billing agreements, or SLA documents. 
              The AI Copilot will use them to provide evidence-backed answers during anomaly investigations.
            </p>
            {!showForm && (
              <button
                onClick={() => setShowForm(true)}
                className="inline-flex items-center gap-2 px-5 py-2.5 bg-emerald-500 hover:bg-emerald-600 text-white text-sm font-semibold rounded-xl shadow-lg shadow-emerald-500/20 transition-all"
              >
                <Plus size={18} />
                Upload Your First Document
              </button>
            )}
          </div>
        ) : (
          /* Document Cards */
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {contracts.map((c) => {
              const date = new Date(c.created_at);
              const formattedDate = date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
              return (
                <div
                  key={c.id}
                  className="group bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl p-5 hover:border-emerald-300 dark:hover:border-emerald-700 hover:shadow-lg hover:shadow-emerald-500/5 transition-all duration-200"
                >
                  <div className="flex items-start justify-between mb-3">
                    <div className="w-10 h-10 rounded-xl bg-emerald-50 dark:bg-emerald-900/20 flex items-center justify-center group-hover:bg-emerald-100 dark:group-hover:bg-emerald-900/40 transition-colors">
                      <FileText size={18} className="text-emerald-600 dark:text-emerald-400" />
                    </div>
                    <div className="flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400">
                      <CheckCircle2 size={12} />
                      <span className="text-[10px] font-bold uppercase tracking-wider">Indexed</span>
                    </div>
                  </div>

                  <h4 className="font-semibold text-gray-900 dark:text-white mb-2 line-clamp-2 leading-tight">
                    {c.title}
                  </h4>

                  <div className="space-y-1.5">
                    {c.vendor_id && (
                      <div className="flex items-center gap-2 text-xs text-gray-500 dark:text-gray-400">
                        <Building2 size={12} />
                        <span>{c.vendor_id}</span>
                      </div>
                    )}
                    <div className="flex items-center gap-2 text-xs text-gray-400 dark:text-gray-500">
                      <Clock size={12} />
                      <span>{formattedDate}</span>
                    </div>
                  </div>
                </div>
              );
            })}

            {/* Add More Card */}
            {!showForm && (
              <button
                onClick={() => setShowForm(true)}
                className="border-2 border-dashed border-gray-200 dark:border-gray-800 rounded-2xl p-5 flex flex-col items-center justify-center gap-2 hover:border-emerald-400 dark:hover:border-emerald-700 hover:bg-emerald-50/30 dark:hover:bg-emerald-900/10 transition-all duration-200 min-h-[140px] group"
              >
                <div className="w-10 h-10 rounded-xl bg-gray-100 dark:bg-gray-800 group-hover:bg-emerald-100 dark:group-hover:bg-emerald-900/30 flex items-center justify-center transition-colors">
                  <Plus size={20} className="text-gray-400 group-hover:text-emerald-500 transition-colors" />
                </div>
                <span className="text-sm font-medium text-gray-400 group-hover:text-emerald-600 dark:group-hover:text-emerald-400 transition-colors">
                  Add Document
                </span>
              </button>
            )}
          </div>
        )}
      </div>
    </main>
  );
}
