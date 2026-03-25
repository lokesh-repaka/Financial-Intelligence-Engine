export interface ValidationResult {
  passed: boolean;
  total_expectations: number;
  failed_expectations: number;
  failures: string[];
  report_path?: string;
  severity: 'critical' | 'warning' | 'ok';
  suite_name: string;
  timestamp: string;
}

export interface ValidationHistoryItem {
  filename: string;
  suite: string;
  passed: boolean;
  severity: 'critical' | 'warning' | 'ok';
  timestamp: string;
  failed_count: number;
}
