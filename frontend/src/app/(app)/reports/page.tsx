"use client";

import React, { useState, useEffect } from 'react';
import { getDailyReport, getWeeklyReport, getExportPdfUrl } from '@/services/report.service';
import { DailyReport, WeeklyReport } from '@/types/reports';
import { Calendar, ChevronLeft, ChevronRight, BarChart3, TrendingUp, AlertTriangle, FileDown } from 'lucide-react';
import { RiskBadge } from '@/components/anomalies/RiskBadge';

export default function ReportsPage() {
  const [activeTab, setActiveTab] = useState<'daily' | 'weekly'>('daily');
  const [reportDate, setReportDate] = useState(new Date().toISOString().split('T')[0]);
  const [dailyReport, setDailyReport] = useState<DailyReport | null>(null);
  const [weeklyReport, setWeeklyReport] = useState<WeeklyReport | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    async function loadReport() {
      setIsLoading(true);
      try {
        if (activeTab === 'daily') {
          const data = await getDailyReport(reportDate);
          setDailyReport(data);
        } else {
          const d = new Date(reportDate);
          const day = d.getDay();
          const diff = d.getDate() - day + (day === 0 ? -6 : 1);
          const monday = new Date(d.setDate(diff)).toISOString().split('T')[0];
          const data = await getWeeklyReport(monday);
          setWeeklyReport(data);
        }
      } catch (err) {
        console.error("Failed to load report", err);
      } finally {
        setIsLoading(false);
      }
    }
    loadReport();
  }, [activeTab, reportDate]);

  const getEffectiveDate = () => {
    if (activeTab === 'daily') return reportDate;
    const d = new Date(reportDate);
    const day = d.getDay();
    const diff = d.getDate() - day + (day === 0 ? -6 : 1);
    return new Date(d.setDate(diff)).toISOString().split('T')[0];
  };

  return (
    <main className="p-8 max-w-6xl mx-auto space-y-8 pb-20">
      <header className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">Financial Reports</h1>
          <p className="text-gray-500">Automated summaries of anomaly patterns and risk impact.</p>
        </div>
        
        <div className="flex bg-gray-100 dark:bg-gray-800 p-1 rounded-xl shrink-0">
          <button 
            onClick={() => setActiveTab('daily')}
            className={`px-4 py-2 rounded-lg text-sm font-bold transition-all ${activeTab === 'daily' ? 'bg-white dark:bg-gray-700 shadow-sm' : 'text-gray-500'}`}
          >
            Daily
          </button>
          <button 
            onClick={() => setActiveTab('weekly')}
            className={`px-4 py-2 rounded-lg text-sm font-bold transition-all ${activeTab === 'weekly' ? 'bg-white dark:bg-gray-700 shadow-sm' : 'text-gray-500'}`}
          >
            Weekly
          </button>
        </div>
      </header>

      <section className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-2 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 px-4 py-2 rounded-xl shadow-sm">
          <Calendar size={18} className="text-gray-400" />
          <input 
            type="date" 
            value={reportDate}
            onChange={(e) => setReportDate(e.target.value)}
            className="bg-transparent border-none outline-none text-sm font-medium"
          />
        </div>

        {(dailyReport || weeklyReport) && !isLoading && (
          <a 
            href={getExportPdfUrl(activeTab, getEffectiveDate())}
            target="_blank"
            className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-xl text-sm font-bold transition-all shadow-lg shadow-blue-500/20"
          >
            <FileDown size={18} />
            Download PDF
          </a>
        )}
      </section>

      {isLoading ? (
        <div className="py-20 text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-blue-500 mx-auto"></div>
          <p className="mt-4 text-gray-500">Generating report data...</p>
        </div>
      ) : activeTab === 'daily' && dailyReport ? (
        <div className="space-y-8 animate-in fade-in slide-in-from-bottom-2">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="p-6 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl shadow-sm">
              <p className="text-xs font-bold text-gray-400 uppercase">Total Txns</p>
              <p className="text-2xl font-bold mt-1">{dailyReport.total_transactions}</p>
            </div>
            <div className="p-6 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl shadow-sm border-l-red-500 border-l-4">
              <p className="text-xs font-bold text-red-500 uppercase">High Risk</p>
              <p className="text-2xl font-bold mt-1">{dailyReport.high_risk_count}</p>
            </div>
            <div className="p-6 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl shadow-sm border-l-amber-500 border-l-4">
              <p className="text-xs font-bold text-amber-500 uppercase">Med Risk</p>
              <p className="text-2xl font-bold mt-1">{dailyReport.medium_risk_count}</p>
            </div>
            <div className="p-6 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl shadow-sm">
              <p className="text-xs font-bold text-blue-500 uppercase">Amount at Risk</p>
              <p className="text-2xl font-bold mt-1">${Number(dailyReport.total_risk_amount).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl overflow-hidden shadow-sm">
              <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50">
                <h3 className="text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-gray-300">Top Risky Users</h3>
              </div>
              <table className="w-full text-left text-sm">
                <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                  {dailyReport.top_risky_users.map((u, i) => (
                    <tr key={i} className="px-6 py-4">
                      <td className="px-6 py-4 font-medium">{u.user_id}</td>
                      <td className="px-6 py-4 text-right">
                        <span className="font-bold text-red-500">{Math.round(u.score)}</span>
                        <span className="text-xs text-gray-400 ml-1">avg score</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl p-8 flex flex-col items-center justify-center text-center space-y-4">
              <div className="w-16 h-16 bg-blue-50 dark:bg-blue-900/20 rounded-full flex items-center justify-center text-blue-500">
                <TrendingUp size={32} />
              </div>
              <div>
                <h3 className="text-lg font-bold italic underline decoration-blue-500/30 decoration-2 underline-offset-4">AI Analysis Summary</h3>
                <p className="text-sm text-gray-600 dark:text-gray-400 mt-3 leading-relaxed">
                  {dailyReport.ai_summary || `Daily transaction volume is stable. Most risk is concentrated in ${dailyReport.high_risk_count} high-value anomalies.`}
                </p>
              </div>
            </div>
          </div>
        </div>
      ) : activeTab === 'weekly' && weeklyReport ? (
        <div className="space-y-8 animate-in fade-in slide-in-from-bottom-2">
           <div className="p-8 bg-blue-600 rounded-3xl text-white relative overflow-hidden shadow-xl shadow-blue-500/20">
              <div className="relative z-10">
                <p className="text-blue-100 font-bold uppercase text-xs tracking-widest">Weekly Impact Summary</p>
                <h2 className="text-4xl font-black mt-2">${Number(weeklyReport.total_amount_at_risk).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</h2>
                <p className="text-blue-100 mt-1 opacity-80 font-medium">Total potential exposure identified this week</p>
              </div>
              <BarChart3 className="absolute right-[-20px] bottom-[-20px] w-64 h-64 text-blue-500 opacity-20" />
           </div>

           <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
              <div className="lg:col-span-2 flex flex-wrap items-end gap-4">
                {weeklyReport.daily_breakdown.map((d, i) => {
                  const maxRisk = Math.max(...weeklyReport.daily_breakdown.map(x => Number(x.total_risk_amount)), 1);
                  const barHeight = (Number(d.total_risk_amount) / maxRisk) * 100;
                  
                  // Avoid timezone shift for display: parse YYYY-MM-DD manually
                  const [y, m, day] = d.report_date.toString().split('-').map(Number);
                  const dateObj = new Date(y, m - 1, day);
                  const dayLabel = dateObj.toLocaleDateString(undefined, { weekday: 'short' });
                  const dateLabel = dateObj.getDate();

                  return (
                    <div key={i} className="flex flex-col items-center space-y-2 min-w-[60px] flex-1 max-w-[100px]">
                      <div className="w-full bg-gray-100 dark:bg-gray-800 rounded-xl relative h-32 overflow-hidden flex flex-col justify-end border border-gray-100 dark:border-gray-800 shadow-inner group">
                        <div 
                          className="bg-indigo-500 w-full transition-all duration-1000 shadow-[0_-4px_12px_rgba(79,70,229,0.3)] relative" 
                          style={{ height: `${barHeight}%` }}
                        >
                           <div className="absolute top-0 left-0 w-full h-1 bg-white/20 opacity-0 group-hover:opacity-100 transition-opacity" />
                        </div>
                        {/* Tooltip on hover */}
                        <div className="absolute inset-0 opacity-0 group-hover:opacity-100 flex items-center justify-center pointer-events-none transition-opacity bg-black/5 bg-opacity-20">
                          <span className="bg-gray-900 text-white text-[9px] px-2 py-1 rounded shadow-lg font-bold">
                            ${Number(d.total_risk_amount).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                          </span>
                        </div>
                      </div>
                      <span className="text-[10px] font-bold text-gray-500 uppercase tracking-tighter">
                        {dayLabel} {dateLabel}
                      </span>
                    </div>
                  );
                })}
                {weeklyReport.daily_breakdown.filter(d => d.total_transactions > 0).length === 0 && (
                  <div className="w-full py-12 text-center text-gray-400 italic bg-gray-50 dark:bg-gray-800/50 rounded-2xl border-2 border-dashed border-gray-100 dark:border-gray-800">
                    No transaction data found for this week.
                  </div>
                )}
              </div>
              <div className="bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-2xl p-6 space-y-4">
                <div className="flex items-center gap-2 text-indigo-500">
                  <TrendingUp size={20} />
                  <h3 className="text-sm font-bold uppercase tracking-wider">AI Trend Insight</h3>
                </div>
                <p className="text-xs text-gray-600 dark:text-gray-400 leading-relaxed italic">
                  {weeklyReport.ai_summary || "Weekly risk remains within expected parameters. Focus on entities with repeated flags for manual verification."}
                </p>
                <div className="pt-4 border-t border-gray-50 dark:border-gray-800">
                  <div className="flex justify-between items-center text-xs">
                    <span className="text-gray-500">WoW Change</span>
                    <span className={`font-bold ${weeklyReport.week_over_week_change > 0 ? 'text-red-500' : 'text-green-500'}`}>
                      {weeklyReport.week_over_week_change > 0 ? '+' : ''}{weeklyReport.week_over_week_change}%
                    </span>
                  </div>
                </div>
              </div>
           </div>
        </div>
      ) : (
        <div className="py-20 text-center text-gray-400 italic border-2 border-dashed border-gray-100 dark:border-gray-800 rounded-3xl">
          Select a date to view the report summary.
        </div>
      )}
    </main>
  );
}
