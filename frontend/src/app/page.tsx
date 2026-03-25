import { redirect } from 'next/navigation';
import { cookies } from 'next/headers';

export default function Home() {
  const cookieStore = cookies();
  const role = cookieStore.get('user_role')?.value;
  const token = cookieStore.get('access_token')?.value;

  if (!token) {
    redirect('/login');
  }

  if (role === 'admin') {
    redirect('/admin/dashboard');
  }

  redirect('/dashboard');
}
