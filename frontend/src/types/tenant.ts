export interface Tenant {
  id: string;
  name: string;
  is_active: boolean;
  api_key: string;
  created_at: string;
  updated_at: string;
}

export interface TenantCreate {
  name: string;
  is_active?: boolean;
}

export interface TenantUpdate {
  name?: string;
  is_active?: boolean;
}
