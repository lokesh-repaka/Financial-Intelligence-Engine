import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/request';

// Routes that only admins can access
const ADMIN_ONLY_ROUTES = [
  '/admin',
];

// Routes that only tenants can access
const TENANT_ONLY_ROUTES = [
  '/dashboard',
  '/upload',
  '/anomalies',
  '/reports',
  '/insights',
  '/copilot',
];

// Routes anyone can access without auth
const PUBLIC_ROUTES = [
  '/login',
  '/admin/login',
];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // 1. Allow public routes
  if (PUBLIC_ROUTES.some(r => pathname.startsWith(r))) {
    return NextResponse.next();
  }

  // 2. Check for access token in cookies
  const token = request.cookies.get('access_token')?.value;
  const role = request.cookies.get('user_role')?.value;

  // 3. No token -> Redirect to appropriate login
  if (!token) {
    if (pathname.startsWith('/admin')) {
      return NextResponse.redirect(new URL('/admin/login', request.url));
    }
    return NextResponse.redirect(new URL('/login', request.url));
  }

  // 4. Role-based guards
  // Admin trying to access tenant route -> Allow (Admins can view tenant workspace)
  // Tenant trying to access admin route -> Redirect to dashboard
  if (pathname.startsWith('/admin') && role !== 'admin') {
    return NextResponse.redirect(new URL('/dashboard', request.url));
  }

  return NextResponse.next();
}

// See "Matching Paths" below to learn more
export const config = {
  matcher: [
    '/((?!api|_next/static|_next/image|favicon.ico).*)',
  ],
};
