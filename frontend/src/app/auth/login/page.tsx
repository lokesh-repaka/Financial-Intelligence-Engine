"use client";

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { apiPost } from '@/services/api';
import { ShieldAlert, KeyRound, Loader2, ArrowRight } from 'lucide-react';
import { toast, Toaster } from 'react-hot-toast';

export default function LoginPage() {
  const [apiKey, setApiKey] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const router = useRouter();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!apiKey.trim()) return;

    setIsLoading(true);
    try {
      // apiPost returns APIResponse<T>
      const response = await apiPost<any>('/auth/token', { api_key: apiKey });
      
      if (response.success && response.data) {
        localStorage.setItem('auth_token', response.data.access_token);
        localStorage.setItem('tenant_id', response.data.tenant_id);
        toast.success("Login successful!");
        router.push('/dashboard');
      } else {
        throw new Error(response.error?.message || "Invalid response from server");
      }
    } catch (err: any) {
      toast.error(err.message || "Invalid API Key");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <main className="min-h-screen bg-gray-50 dark:bg-black flex flex-col items-center justify-center p-4">
      <Toaster position="top-right" />
      
      <div className="w-full max-w-md space-y-8">
        <div className="text-center space-y-2">
          <div className="w-16 h-16 bg-blue-600 rounded-2xl flex items-center justify-center mx-auto shadow-xl shadow-blue-500/20">
            <ShieldAlert className="text-white" size={32} />
          </div>
          <h1 className="text-3xl font-black tracking-tight text-gray-900 dark:text-white">FinIntel AI</h1>
          <p className="text-gray-500 dark:text-gray-400 font-medium">Enterprise Anomaly Detection</p>
        </div>

        <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 p-8 rounded-3xl shadow-xl space-y-6">
          <div className="space-y-2 text-center">
            <h2 className="text-xl font-bold">Welcome Back</h2>
            <p className="text-sm text-gray-500">Enter your organizational API Key to access the dashboard.</p>
          </div>

          <form onSubmit={handleLogin} className="space-y-4">
            <div className="space-y-2">
              <label className="text-xs font-bold text-gray-400 uppercase tracking-widest ml-1">API Key</label>
              <div className="relative">
                <KeyRound className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400" size={18} />
                <input 
                  type="password" 
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="sk_live_..."
                  className="w-full pl-12 pr-4 py-3 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-2xl focus:ring-2 focus:ring-blue-500 outline-none transition-all font-mono text-sm"
                  required
                />
              </div>
            </div>

            <button 
              type="submit"
              disabled={isLoading || !apiKey.trim()}
              className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white py-4 rounded-2xl font-bold flex items-center justify-center gap-2 shadow-lg shadow-blue-500/20 transition-all group"
            >
              {isLoading ? (
                <Loader2 size={20} className="animate-spin" />
              ) : (
                <>
                  Connect Instance
                  <ArrowRight size={18} className="group-hover:translate-x-1 transition-transform" />
                </>
              )}
            </button>
          </form>

          <div className="pt-4 text-center">
            <p className="text-[10px] text-gray-400 uppercase font-black tracking-widest leading-relaxed">
              Secure AES-256 Encrypted Session<br/>
              Isolated Tenant Context Enabled
            </p>
          </div>
        </div>
      </div>
    </main>
  );
}
