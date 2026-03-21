"use client";

import useSWR from 'swr';
import { getDashboardOverview, getTopRisky, getRiskDistribution } from '@/services/dashboard.service';
import { DashboardOverview, TopRiskyItem, RiskDistribution } from '@/types/dashboard';

// Fetcher for SWR
const dashboardFetcher = async ([dateFrom, dateTo]: [string | undefined, string | undefined]) => {
  const [overview, topRisky, distribution] = await Promise.all([
    getDashboardOverview(dateFrom, dateTo),
    getTopRisky('user_id'),
    getRiskDistribution()
  ]);
  return { overview, topRisky, distribution };
};

export function useDashboard(dateFrom?: string, dateTo?: string) {
  const { data, error, isLoading, mutate } = useSWR(
    ['dashboard-data', dateFrom, dateTo],
    () => dashboardFetcher([dateFrom, dateTo]),
    {
      revalidateOnFocus: false,
      dedupingInterval: 60000, // 1 minute
    }
  );

  return { 
    overview: data?.overview || null, 
    topRisky: data?.topRisky || [], 
    distribution: data?.distribution || null, 
    isLoading, 
    error: error?.message || null,
    refresh: mutate
  };
}
