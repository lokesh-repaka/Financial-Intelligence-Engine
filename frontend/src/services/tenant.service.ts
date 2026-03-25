import { apiGet, apiPost, apiPatch } from './api';
import { Tenant, TenantCreate, TenantUpdate } from '../types/tenant';

export const tenantService = {
  getTenants: async (): Promise<Tenant[]> => {
    const response = await apiGet<Tenant[]>('/tenants/');
    if (!response.success || !response.data) {
      throw new Error(response.error?.message || 'Failed to fetch tenants');
    }
    return response.data;
  },

  createTenant: async (data: TenantCreate): Promise<Tenant> => {
    const response = await apiPost<Tenant>('/tenants/', data);
    if (!response.success || !response.data) {
      throw new Error(response.error?.message || 'Failed to create tenant');
    }
    return response.data;
  },

  updateTenant: async (id: string, data: TenantUpdate): Promise<Tenant> => {
    const response = await apiPatch<Tenant>(`/tenants/${id}`, data);
    if (!response.success || !response.data) {
      throw new Error(response.error?.message || 'Failed to update tenant');
    }
    return response.data;
  },

  rotateApiKey: async (id: string): Promise<Tenant> => {
    const response = await apiPost<Tenant>(`/tenants/${id}/rotate-key`);
    if (!response.success || !response.data) {
      throw new Error(response.error?.message || 'Failed to rotate API key');
    }
    return response.data;
  }
};
