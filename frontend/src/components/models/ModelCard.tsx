'use client';

import React, { useState, useEffect } from 'react';
import { RegisteredModel, ModelVersion } from '@/types/models';
import { modelService } from '@/services/model.service';
import VersionTable from './VersionTable';
import { Loader2, RotateCcw } from 'lucide-react';

interface ModelCardProps {
  model: RegisteredModel;
}

const ModelCard: React.FC<ModelCardProps> = ({ model }) => {
  const [versions, setVersions] = useState<ModelVersion[]>([]);
  const [loading, setLoading] = useState(false);
  const [rollbackLoading, setRollbackLoading] = useState(false);

  const fetchVersions = async () => {
    setLoading(true);
    try {
      const data = await modelService.getVersions(model.name);
      // Sort by version descending
      data.sort((a, b) => parseInt(b.version) - parseInt(a.version));
      setVersions(data);
    } catch (error) {
      console.error(`Failed to fetch versions for ${model.name}`, error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchVersions();
  }, [model.name]);

  const handleRollback = async () => {
    if (!confirm(`Are you sure you want to rollback ${model.name} to the previous version?`)) return;
    
    setRollbackLoading(true);
    try {
      await modelService.rollback(model.name);
      await fetchVersions();
    } catch (error) {
      alert(`Rollback failed: ${error}`);
    } finally {
      setRollbackLoading(false);
    }
  };

  const productionVersion = model.latest_versions.find(v => v.stage === 'Production')?.version || 'N/A';
  const stagingVersion = model.latest_versions.find(v => v.stage === 'Staging')?.version || 'N/A';

  return (
    <div className="bg-white dark:bg-gray-900 rounded-lg border border-gray-200 dark:border-gray-800 shadow-sm mb-6 overflow-hidden">
      <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-800 flex flex-row items-center justify-between bg-gray-50 dark:bg-gray-800/50">
        <div>
          <h3 className="text-lg font-bold text-gray-900 dark:text-white">{model.name}</h3>
          <div className="flex gap-4 mt-1 text-sm text-gray-500 dark:text-gray-400">
            <span>Production: <span className="font-semibold text-green-600 dark:text-green-400">v{productionVersion}</span></span>
            <span>Staging: <span className="font-semibold text-amber-600 dark:text-amber-400">v{stagingVersion}</span></span>
          </div>
        </div>
        <button 
          onClick={handleRollback}
          disabled={rollbackLoading}
          className="inline-flex items-center px-3 py-1.5 border border-gray-300 dark:border-gray-700 shadow-sm text-sm font-medium rounded-md text-gray-700 dark:text-gray-200 bg-white dark:bg-gray-800 hover:bg-gray-50 dark:hover:bg-gray-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
        >
          {rollbackLoading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <RotateCcw className="mr-2 h-4 w-4" />}
          Rollback
        </button>
      </div>
      <div className="p-6">
        {loading ? (
          <div className="flex justify-center p-4">
            <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
          </div>
        ) : (
          <VersionTable 
            modelName={model.name} 
            versions={versions} 
            onPromote={fetchVersions} 
          />
        )}
      </div>
    </div>
  );
};

export default ModelCard;
