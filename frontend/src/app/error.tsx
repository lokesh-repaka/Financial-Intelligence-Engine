"use client";

import { useEffect } from "react";
import { AlertCircle, RefreshCcw, Home } from "lucide-react";
import Link from "next/link";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Application error boundary caught:", error);
  }, [error]);

  return (
    <div className="min-h-screen flex flex-col items-center justify-center p-6 bg-gray-50 dark:bg-black text-center">
      <div className="w-20 h-20 bg-red-100 dark:bg-red-900/20 rounded-full flex items-center justify-center text-red-600 dark:text-red-400 mb-6">
        <AlertCircle size={40} />
      </div>
      
      <h1 className="text-3xl font-black tracking-tight mb-2">Something went wrong</h1>
      <p className="text-gray-500 dark:text-gray-400 mb-8 max-w-md mx-auto">
        We encountered an unexpected error. Our system engineers have been notified.
      </p>

      <div className="flex flex-col sm:flex-row gap-4">
        <button
          onClick={() => reset()}
          className="bg-blue-600 hover:bg-blue-700 text-white px-6 py-3 rounded-2xl font-bold flex items-center justify-center gap-2 transition-all shadow-lg shadow-blue-500/20"
        >
          <RefreshCcw size={18} />
          Try Again
        </button>
        <Link
          href="/dashboard"
          className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 px-6 py-3 rounded-2xl font-bold flex items-center justify-center gap-2 hover:bg-gray-50 transition-all shadow-sm"
        >
          <Home size={18} />
          Go to Dashboard
        </Link>
      </div>

      <div className="mt-12 pt-8 border-t border-gray-100 dark:border-gray-800 w-full max-w-md">
        <p className="text-[10px] text-gray-400 uppercase font-black tracking-widest leading-relaxed">
          Error Digest: {error.digest || 'Internal Runtime Failure'}<br/>
          FinIntel AI Resilience Layer Active
        </p>
      </div>
    </div>
  );
}
