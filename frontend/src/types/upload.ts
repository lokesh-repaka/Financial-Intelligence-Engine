export interface PreprocessingFinding {
  step: string;
  severity: 'info' | 'warning' | 'error';
  message: string;
  affected_rows: number;
  action_taken: string;
}

export interface DataSummary {
  total_rows: number;
  valid_rows: number;
  excluded_rows: number;
  flagged_rows: number;
  date_range_start: string;
  date_range_end: string;
  total_amount: number;
  average_amount: number;
  min_amount: number;
  max_amount: number;
  unique_users: number;
  unique_vendors: number;
  unique_accounts: number;
  transaction_type_breakdown: Record<string, number>;
}

export interface PreprocessingReport {
  session_id: string;
  original_row_count: number;
  processed_row_count: number;
  excluded_row_count: number;
  flagged_row_count: number;
  column_mapping: Record<string, string>;
  findings: PreprocessingFinding[];
  data_summary: DataSummary;
  preview_rows: Record<string, any>[];
  flagged_rows: Record<string, any>[];
  excluded_rows: Record<string, any>[];
  can_proceed: boolean;
}

export interface RowEdit {
  row_index: number;
  field: string;
  new_value: any;
}

export interface ConfirmUploadRequest {
  row_edits: RowEdit[];
  include_flagged: boolean;
  excluded_row_indices: number[];
}

export interface ConfirmUploadResponse {
  job_id: string;
  row_count: number;
  excluded_count: number;
  flagged_saved_count: number;
}

export interface UploadResponse {
  job_id: string;
  status: string;
  row_count: number;
  column_mapping: Record<string, string>;
  validation_errors: string[];
  unmapped_columns: string[];
}
