"use client";

import React from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { 
  LayoutDashboard, 
  Upload, 
  ShieldAlert, 
  MessageSquare, 
  BarChart3,
  Settings,
  LogOut,
  FileText,
  Database,
  GitBranch,
  ShieldCheck,
  ChevronLeft,
  ArrowRightLeft,
  Building2,
  Activity,
  User
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';

const analysisItems = [
  { name: 'Dashboard', href: '/dashboard', icon: LayoutDashboard },
  { name: 'Upload Data', href: '/upload', icon: Upload },
  { name: 'Anomalies', href: '/anomalies', icon: ShieldAlert },
  { name: 'AI Copilot', href: '/copilot', icon: MessageSquare },
  { name: 'Insights', href: '/insights', icon: BarChart3 },
  { name: 'Reports', href: '/reports', icon: FileText },
];

const adminItems = [
  { name: 'Admin Dashboard', href: '/admin/dashboard', icon: LayoutDashboard },
  { name: 'Model Registry', href: '/admin/models', icon: GitBranch },
  { name: 'Tenants', href: '/admin/tenants', icon: Building2 },
  { name: 'Pipeline', href: '/admin/pipeline', icon: Activity },
  { name: 'Model Monitoring', href: '/admin/monitoring', icon: ShieldCheck },
  { name: 'System Config', href: '/admin/config', icon: Settings },
];

export const Sidebar = () => {
  const pathname = usePathname();
  const { auth, logout } = useAuth();
  const isAdminMode = pathname.startsWith('/admin');

  const NavLink = ({ item, isActive, variant = "tenant" }: { item: any, isActive: boolean, variant?: "tenant" | "admin" }) => (
    <Link
      href={item.href}
      className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
        isActive 
          ? (variant === "admin" 
              ? "bg-indigo-500/10 text-indigo-400 border border-indigo-500/20"
              : "bg-blue-50 text-blue-600 dark:bg-blue-900/20 dark:text-blue-400 border border-blue-100 dark:border-blue-800")
          : (variant === "admin"
              ? "text-slate-400 hover:bg-slate-800 hover:text-white"
              : "text-gray-600 hover:bg-gray-50 dark:text-gray-400 dark:hover:bg-gray-800")
      }`}
    >
      <item.icon size={18} />
      {item.name}
    </Link>
  );

  return (
    <aside className={`w-64 h-screen sticky top-0 border-r flex flex-col transition-colors duration-300 ${
      isAdminMode 
        ? "bg-slate-900 border-slate-800" 
        : "bg-white dark:bg-gray-900 border-gray-200 dark:border-gray-800"
    }`}>
      
      {/* Brand Header */}
      <div className="p-6">
        <div className="flex items-center gap-3 mb-4">
          <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${isAdminMode ? 'bg-indigo-600' : 'bg-blue-600'}`}>
            <ShieldAlert className="text-white" size={20} />
          </div>
          <div>
            <span className={`font-bold text-lg tracking-tight block ${isAdminMode ? 'text-white' : 'dark:text-white'}`}>FinIntel AI</span>
            <span className={`text-[10px] uppercase tracking-widest font-bold ${isAdminMode ? 'text-indigo-400' : 'text-blue-500'}`}>
              {isAdminMode ? 'Admin Console' : 'Auditor Workspace'}
            </span>
          </div>
        </div>

        {/* User Info */}
        <div className={`flex items-center gap-2 p-2 rounded-xl border ${isAdminMode ? 'bg-slate-800/50 border-slate-700 text-slate-300' : 'bg-gray-50 dark:bg-gray-800 border-gray-100 dark:border-gray-700 text-gray-600 dark:text-gray-400'}`}>
            <div className="w-6 h-6 rounded-full bg-gray-200 dark:bg-gray-700 flex items-center justify-center">
                <User size={12} />
            </div>
            <div className="text-[10px] font-bold truncate max-w-[140px]">
                {auth.displayName || (auth.role === 'admin' ? 'Administrator' : 'Tenant')}
            </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-4">
        {/* Switcher Context Button - ONLY show if user is admin */}
        {auth.role === 'admin' && (
            !isAdminMode ? (
            <Link 
                href="/admin/models"
                className="flex items-center justify-between gap-3 px-3 py-3 mb-6 rounded-lg bg-indigo-500/10 text-indigo-400 hover:bg-indigo-500/20 border border-indigo-500/20 transition-all group"
            >
                <div className="flex items-center gap-2">
                <ShieldCheck size={16} />
                <span className="text-xs font-bold">System Admin</span>
                </div>
                <ArrowRightLeft size={14} className="opacity-50" />
            </Link>
            ) : (
            <Link 
                href="/dashboard"
                className="flex items-center gap-2 px-3 py-2 mb-6 text-sm font-medium text-slate-400 hover:text-white transition-colors"
            >
                <ChevronLeft size={16} />
                Back to Workspace
            </Link>
            )
        )}

        <nav className="space-y-1">
          {isAdminMode ? (
            <>
              {adminItems.map((item) => (
                <NavLink 
                  key={item.name} 
                  item={item} 
                  isActive={pathname.startsWith(item.href)} 
                  variant="admin"
                />
              ))}
              <a
                href="http://localhost:5001"
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium text-slate-400 hover:bg-slate-800 hover:text-white transition-colors"
              >
                <Database size={18} />
                MLflow Console
              </a>
            </>
          ) : (
            analysisItems.map((item) => (
              <NavLink 
                key={item.name} 
                item={item} 
                isActive={pathname === item.href || (item.href !== '/dashboard' && pathname.startsWith(item.href))} 
              />
            ))
          )}
        </nav>
      </div>

      {/* Footer */}
      <div className={`p-4 border-t space-y-1 ${isAdminMode ? 'border-slate-800' : 'border-gray-100 dark:border-gray-800'}`}>
        {!isAdminMode && (
            <Link 
            href="/settings"
            className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                pathname === "/settings" 
                ? "bg-blue-50 text-blue-600 dark:bg-blue-900/20 dark:text-blue-400" 
                : "text-gray-600 hover:bg-gray-50 dark:text-gray-400 dark:hover:bg-gray-800"
            }`}
            >
            <Settings size={18} />
            Settings
            </Link>
        )}
        <button 
          onClick={logout}
          className="w-full flex items-center gap-3 px-3 py-2 text-sm font-medium text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-900/20 rounded-lg transition-colors"
        >
          <LogOut size={18} />
          Logout
        </button>
      </div>
    </aside>
  );
};
