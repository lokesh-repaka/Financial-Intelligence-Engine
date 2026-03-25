'use client';

import React, { useState, useEffect } from 'react';
import { 
  Users, 
  Cpu, 
  Activity, 
  ShieldCheck, 
  Database, 
  ArrowRight,
  TrendingUp,
  CheckCircle2,
  Clock,
  Layers,
  Settings,
  LayoutDashboard
} from 'lucide-react';
import Link from 'next/link';
import { tenantService } from '@/services/tenant.service';
import { modelService } from '@/services/model.service';
import { monitoringService } from '@/services/monitoring.service';

export default function AdminDashboardPage() {
  const [stats, setStats] = useState({
    tenants: 0,
    models: 0,
    activeJobs: 0,
    healthScore: 98,
    lastBackup: '2 hours ago',
    driftStatus: 'Healthy'
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchStats() {
      try {
        const [tenants, models, drift] = await Promise.all([
          tenantService.getTenants(),
          modelService.getModels(),
          monitoringService.getLatestDrift()
        ]);
        
        setStats({
          tenants: tenants.length,
          models: models.length,
          activeJobs: 0,
          healthScore: 98,
          lastBackup: '2 hours ago',
          driftStatus: drift ? (drift.prediction_drift_score < 0.1 ? 'Healthy' : 'Needs Attention') : 'Healthy'
        });
      } catch (err) {
        console.error("Failed to fetch admin stats", err);
      } finally {
        setLoading(false);
      }
    }
    fetchStats();
  }, []);

  const StatCard = ({ title, value, icon: Icon, color, trend, href }: any) => (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 rounded-2xl shadow-sm hover:shadow-md transition-all group">
      <div className="flex justify-between items-start mb-4">
        <div className={`p-3 rounded-xl ${color} bg-opacity-10`}>
          <Icon className={`${color.replace('bg-', 'text-')}`} size={24} />
        </div>
        {trend && (
          <span className="text-xs font-bold text-emerald-500 flex items-center gap-1">
            <TrendingUp size={12} /> {trend}
          </span>
        )}
      </div>
      <div>
        <h3 className="text-slate-500 dark:text-slate-400 text-sm font-medium mb-1">{title}</h3>
        <p className="text-2xl font-bold text-slate-900 dark:text-white">{value}</p>
      </div>
      {href && (
        <Link href={href} className="mt-4 flex items-center text-xs font-bold text-indigo-500 hover:text-indigo-600 transition-colors group-hover:translate-x-1 duration-200">
          View Details <ArrowRight size={14} className="ml-1" />
        </Link>
      )}
    </div>
  );

  return (
    <main className="p-8 max-w-7xl mx-auto space-y-8 pb-20">
      <header>
        <div className="flex items-center gap-3 mb-2">
            <div className="w-10 h-10 rounded-xl bg-indigo-600 flex items-center justify-center shadow-lg shadow-indigo-500/20">
                <ShieldCheck className="text-white" size={24} />
            </div>
            <div>
                <h1 className="text-3xl font-bold text-slate-900 dark:text-white tracking-tight">System Control Center</h1>
                <p className="text-slate-500 dark:text-slate-400 font-medium text-sm italic">Global monitoring & administrative governance</p>
            </div>
        </div>
      </header>

      {/* Primary Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <StatCard 
          title="Active Tenants" 
          value={loading ? '...' : stats.tenants} 
          icon={Users} 
          color="bg-blue-500" 
          trend="+12% this month"
          href="/admin/tenants"
        />
        <StatCard 
          title="ML Models" 
          value={loading ? '...' : stats.models} 
          icon={Cpu} 
          color="bg-indigo-500" 
          href="/admin/models"
        />
        <StatCard 
          title="Drift Status" 
          value={loading ? '...' : stats.driftStatus} 
          icon={Activity} 
          color={stats.driftStatus === 'Healthy' ? 'bg-emerald-500' : 'bg-amber-500'} 
          href="/admin/monitoring"
        />
        <StatCard 
          title="System Health" 
          value={loading ? '...' : `${stats.healthScore}%`} 
          icon={ShieldCheck} 
          color="bg-purple-500" 
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Recent Pipeline Jobs */}
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-hidden">
          <div className="p-6 border-b border-slate-100 dark:border-slate-800 flex justify-between items-center">
            <h3 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Layers size={18} className="text-indigo-500" />
              Recent System Pipelines
            </h3>
            <Link href="/admin/pipeline" className="text-xs font-bold text-indigo-500 hover:underline">View All</Link>
          </div>
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {[
              { name: 'Weekly Retraining', status: 'Completed', time: 'Today, 2:00 AM', type: 'ML' },
              { name: 'Great Expectations Sync', status: 'Completed', time: 'Yesterday, 11:45 PM', type: 'Data' },
              { name: 'Tenant B Model Deployment', status: 'Failed', time: 'Mar 20, 4:12 PM', type: 'ML' },
              { name: 'System Performance Audit', status: 'Completed', time: 'Mar 19, 9:00 AM', type: 'System' },
            ].map((job, i) => (
              <div key={i} className="p-4 flex items-center justify-between hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
                <div className="flex items-center gap-4">
                  <div className={`w-2 h-2 rounded-full ${job.status === 'Completed' ? 'bg-emerald-500' : 'bg-red-500'}`} />
                  <div>
                    <p className="text-sm font-bold text-slate-800 dark:text-slate-200">{job.name}</p>
                    <p className="text-[10px] text-slate-400 uppercase font-black tracking-widest">{job.type} • {job.time}</p>
                  </div>
                </div>
                <div className={`text-[10px] font-bold px-2 py-1 rounded-md ${job.status === 'Completed' ? 'bg-emerald-50 dark:bg-emerald-900/20 text-emerald-600' : 'bg-red-50 dark:bg-red-900/20 text-red-600'}`}>
                  {job.status.toUpperCase()}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* System Quick Links */}
        <div className="space-y-6">
          <div className="bg-slate-900 rounded-2xl p-6 text-white overflow-hidden relative border border-slate-800">
            <div className="absolute top-0 right-0 w-32 h-32 bg-indigo-500/10 rounded-full -translate-y-1/2 translate-x-1/2 blur-2xl" />
            <h3 className="font-bold mb-4 relative z-10">Infrastructure Status</h3>
            <div className="space-y-4 relative z-10">
              <div className="flex justify-between items-center">
                <span className="text-slate-400 text-sm">Postgres/pgvector</span>
                <span className="text-emerald-400 text-xs font-bold flex items-center gap-1">
                  <CheckCircle2 size={12} /> Online
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400 text-sm">Redis Broker</span>
                <span className="text-emerald-400 text-xs font-bold flex items-center gap-1">
                  <CheckCircle2 size={12} /> Online
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400 text-sm">MLflow Tracking</span>
                <span className="text-emerald-400 text-xs font-bold flex items-center gap-1">
                  <CheckCircle2 size={12} /> Online
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400 text-sm">Celery Workers</span>
                <span className="text-amber-400 text-xs font-bold flex items-center gap-1">
                  <Clock size={12} /> 2 Active
                </span>
              </div>
            </div>
            <a 
              href="http://localhost:5001" 
              target="_blank" 
              rel="noopener noreferrer"
              className="w-full mt-6 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold py-3 rounded-xl flex items-center justify-center gap-2 transition-all shadow-lg shadow-indigo-600/20"
            >
              <Database size={14} />
              Launch MLflow UI
            </a>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 rounded-2xl shadow-sm">
            <h3 className="font-bold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
              <Settings size={18} className="text-slate-400" />
              Quick Config
            </h3>
            <div className="space-y-2">
                <Link href="/admin/config" className="block w-full text-left px-3 py-2 rounded-lg text-xs font-medium text-slate-600 dark:text-slate-400 hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors">
                    Global Risk Thresholds
                </Link>
                <Link href="/admin/tenants" className="block w-full text-left px-3 py-2 rounded-lg text-xs font-medium text-slate-600 dark:text-slate-400 hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors">
                    Onboard New Tenant
                </Link>
                <Link href="/admin/monitoring" className="block w-full text-left px-3 py-2 rounded-lg text-xs font-medium text-slate-600 dark:text-slate-400 hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors">
                    Data Validation Rules
                </Link>
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}
