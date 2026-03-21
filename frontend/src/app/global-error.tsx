"use client";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen flex flex-col items-center justify-center bg-black text-white p-6 text-center antialiased">
        <div className="w-24 h-24 bg-red-500/10 rounded-3xl flex items-center justify-center text-red-500 mb-8 border border-red-500/20 shadow-2xl shadow-red-500/10">
          <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
        </div>
        
        <h1 className="text-4xl font-black tracking-tight mb-4 uppercase italic">Critical System Failure</h1>
        <p className="text-gray-400 mb-12 max-w-lg mx-auto font-medium leading-relaxed">
          The FinIntel AI core has encountered a catastrophic runtime error. 
          The integrity of the root layout has been compromised.
        </p>
        
        <div className="bg-red-950/20 border border-red-900/30 p-4 rounded-2xl mb-12 max-w-xl w-full">
          <p className="text-xs font-mono text-red-400 break-all overflow-hidden">
            {error.digest || error.message || 'FATAL_UNKNOWN_EXCEPTION'}
          </p>
        </div>

        <button
          onClick={() => reset()}
          className="bg-white text-black hover:bg-gray-200 px-10 py-4 rounded-2xl font-black uppercase tracking-widest text-sm transition-all shadow-xl shadow-white/5 active:scale-95"
        >
          Re-Initialize Application
        </button>

        <p className="mt-16 text-[10px] text-gray-600 uppercase font-bold tracking-[0.2em]">
          Resilience Protocol v3.0 // Security Context Maintained
        </p>
      </body>
    </html>
  );
}
