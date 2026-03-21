export interface UploadResponse {
  job_id: string;
  status: 'ingested' | 'partial' | 'failed';
  row_count: number;
  column_mapping: Record<string, string>;
  validation_errors: string[];
  unmapped_columns: string[];
}
