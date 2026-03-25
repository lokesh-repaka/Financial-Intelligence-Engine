export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  role: 'admin' | 'tenant';
}

export interface MeResponse {
  role: 'admin' | 'tenant';
  id: string;
  display_name?: string;
  username?: string;
}

export interface AuthState {
  isAuthenticated: boolean;
  role: 'admin' | 'tenant' | null;
  userId: string | null;
  displayName: string | null;
  accessToken: string | null;
  refreshToken: string | null;
  isLoading: boolean;
}
