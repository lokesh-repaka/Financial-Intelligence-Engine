'use client';

import React, { useState, useEffect } from 'react';
import { Tenant } from '@/types/tenant';
import { tenantService } from '@/services/tenant.service';
import { 
  Loader2, 
  Plus, 
  Key, 
  RefreshCcw, 
  Shield, 
  Building2, 
  CheckCircle2, 
  XCircle,
  Copy,
  Search
} from 'lucide-react';
import { toast, Toaster } from 'react-hot-toast';

export default function TenantManagementPage() {
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [isAdding, setIsAdding] = useState(false);
  const [isCreating, setIsCreating] = useState(false);
  const [newTenantName, setNewTenantName] = useState('');

  const fetchTenants = async () => {
    setLoading(true);
    try {
      const data = await tenantService.getTenants();
      setTenants(data);
    } catch (error) {
      toast.error('Failed to load tenants');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTenants();
  }, []);

  const handleCreateTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTenantName.trim() || isCreating) return;

    setIsCreating(true);
    try {
      const tenant = await tenantService.createTenant({ name: newTenantName });
      setTenants([...tenants, tenant]);
      setNewTenantName('');
      setIsAdding(false);
      toast.success('Tenant created successfully');
    } catch (error: any) {
      toast.error(error.message || 'Failed to create tenant');
    } finally {
      setIsCreating(false);
    }
  };

  const handleRotateKey = async (id: string) => {
    if (!confirm('Are you sure? Programs using the old key will stop working immediately.')) return;

    try {
      const updated = await tenantService.rotateApiKey(id);
      setTenants(tenants.map(t => t.id === id ? updated : t));
      toast.success('API Key rotated');
    } catch (error) {
      toast.error('Rotation failed');
    }
  };

  const toggleStatus = async (tenant: Tenant) => {
    try {
      const updated = await tenantService.updateTenant(tenant.id, { is_active: !tenant.is_active });
      setTenants(tenants.map(t => t.id === tenant.id ? updated : t));
      toast.success(`Tenant ${updated.is_active ? 'activated' : 'deactivated'}`);
    } catch (error) {
      toast.error('Update failed');
    }
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    toast.success('Copied to clipboard');
  };

  const filteredTenants = tenants.filter(t => 
    t.name.toLowerCase().includes(searchTerm.toLowerCase()) || 
    t.id.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="container mx-auto py-8 px-4 max-w-6xl">
      <Toaster position="top-right" />
      
      <div className="flex flex-col md:flex-row md:items-center justify-between mb-8 gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white flex items-center gap-3">
            <Building2 className="text-indigo-600" />
            Tenant Management
          </h1>
          <p className="text-gray-500 dark:text-gray-400 mt-1 font-medium">
            Provision departments, rotate API keys, and manage data isolation.
          </p>
        </div>
        <button 
          onClick={() => setIsAdding(true)}
          className="inline-flex items-center px-4 py-2 border border-transparent shadow-sm text-sm font-bold rounded-xl text-white bg-indigo-600 hover:bg-indigo-700 transition-all gap-2"
        >
          <Plus size={18} />
          Add New Tenant
        </button>
      </div>

      <div className="bg-white dark:bg-gray-900 rounded-2xl border border-gray-200 dark:border-gray-800 shadow-sm overflow-hidden mb-8">
        <div className="p-4 border-b border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/50 flex items-center gap-3">
          <Search size={18} className="text-gray-400" />
          <input 
            type="text"
            placeholder="Search by name or ID..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="bg-transparent border-none outline-none text-sm w-full font-medium"
          />
        </div>

        {loading ? (
          <div className="p-12 flex justify-center">
            <Loader2 className="h-8 w-8 animate-spin text-indigo-600" />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="bg-gray-50/50 dark:bg-gray-800/30 text-gray-500 dark:text-gray-400 font-bold uppercase text-[10px] tracking-widest">
                  <th className="px-6 py-4">Tenant Name / ID</th>
                  <th className="px-6 py-4">Status</th>
                  <th className="px-6 py-4">API Configuration</th>
                  <th className="px-6 py-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                {filteredTenants.map((tenant) => (
                  <tr key={tenant.id} className="hover:bg-gray-50/50 dark:hover:bg-gray-800/20 transition-colors">
                    <td className="px-6 py-5">
                      <div className="font-bold text-gray-900 dark:text-white">{tenant.name}</div>
                      <div className="text-[10px] font-mono text-gray-400 mt-1 flex items-center gap-1">
                        {tenant.id}
                        <button onClick={() => copyToClipboard(tenant.id)} className="hover:text-indigo-500">
                          <Copy size={10} />
                        </button>
                      </div>
                    </td>
                    <td className="px-6 py-5">
                      <button 
                        onClick={() => toggleStatus(tenant)}
                        className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider transition-colors ${
                          tenant.is_active 
                            ? 'bg-green-50 text-green-700 dark:bg-green-900/20 dark:text-green-400 border border-green-100 dark:border-green-900/30' 
                            : 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400 border border-gray-200 dark:border-gray-700'
                        }`}
                      >
                        {tenant.is_active ? <CheckCircle2 size={12}/> : <XCircle size={12}/>}
                        {tenant.is_active ? 'Active' : 'Inactive'}
                      </button>
                    </td>
                    <td className="px-6 py-5">
                      <div className="flex items-center gap-3">
                        <div className="bg-gray-100 dark:bg-gray-800 px-3 py-1.5 rounded-lg font-mono text-xs text-gray-600 dark:text-gray-300 flex items-center gap-2 max-w-[200px] truncate">
                          <Key size={12} className="text-amber-500 shrink-0" />
                          {tenant.api_key}
                        </div>
                        <button 
                          onClick={() => copyToClipboard(tenant.api_key)}
                          className="p-1.5 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-md text-gray-400 hover:text-indigo-500 transition-all"
                          title="Copy API Key"
                        >
                          <Copy size={14} />
                        </button>
                      </div>
                    </td>
                    <td className="px-6 py-5 text-right">
                      <button 
                        onClick={() => handleRotateKey(tenant.id)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-amber-600 hover:bg-amber-50 dark:hover:bg-amber-900/20 rounded-lg transition-all"
                      >
                        <RefreshCcw size={14} />
                        Rotate Key
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add Tenant Modal Overlay */}
      {isAdding && (
        <div className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-2xl w-full max-w-md overflow-hidden border border-gray-200 dark:border-gray-800">
            <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-800 flex items-center justify-between">
              <h2 className="font-bold text-lg">Add New Tenant</h2>
              <button onClick={() => setIsAdding(false)} className="text-gray-400 hover:text-gray-600">
                <XCircle size={20} />
              </button>
            </div>
            <form onSubmit={handleCreateTenant} className="p-6 space-y-4">
              <div className="space-y-2">
                <label className="text-xs font-bold text-gray-500 uppercase tracking-tight">Organization Name</label>
                <input 
                  autoFocus
                  type="text"
                  value={newTenantName}
                  onChange={(e) => setNewTenantName(e.target.value)}
                  placeholder="e.g. Accounts Payable Dept"
                  className="w-full px-4 py-3 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:ring-2 focus:ring-indigo-500 outline-none transition-all"
                />
              </div>
              <div className="flex gap-3 pt-2">
                <button 
                  type="button"
                  onClick={() => setIsAdding(false)}
                  className="flex-1 px-4 py-3 border border-gray-200 dark:border-gray-700 rounded-xl text-sm font-bold text-gray-600 hover:bg-gray-50 transition-all"
                >
                  Cancel
                </button>
                <button 
                  type="submit"
                  disabled={isCreating}
                  className="flex-1 px-4 py-3 bg-indigo-600 text-white rounded-xl text-sm font-bold hover:bg-indigo-700 shadow-lg shadow-indigo-500/20 transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
                >
                  {isCreating ? (
                    <>
                      <Loader2 size={18} className="animate-spin" />
                      Creating...
                    </>
                  ) : (
                    'Create Tenant'
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
