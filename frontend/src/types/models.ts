export interface ModelVersion {
  version: string;
  stage: 'Production' | 'Staging' | 'Archived' | 'None';
  run_id: string;
  creation_timestamp?: number;
  status?: string;
  metrics?: Record<string, number>;
  data_hash?: string;
}

export interface RegisteredModel {
  name: string;
  latest_versions: ModelVersion[];
}

export interface PromoteModelRequest {
  version: string;
  stage: 'Production' | 'Staging' | 'Archived' | 'None';
}
