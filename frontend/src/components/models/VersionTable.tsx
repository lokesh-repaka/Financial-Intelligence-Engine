'use client';

import React from 'react';
import { ModelVersion } from '@/types/models';
import { modelService } from '@/services/model.service';
import { PlayCircle, ShieldCheck, Archive, Database } from 'lucide-react';

interface VersionTableProps {
  modelName: string;
  versions: ModelVersion[];
  onPromote: () => void;
}

const VersionTable: React.FC<VersionTableProps> = ({ modelName, versions, onPromote }) => {
  const handlePromote = async (version: string, stage: 'Production' | 'Staging' | 'Archived') => {
    try {
      await modelService.promoteVersion(modelName, { version, stage });
      onPromote();
    } catch (error) {
      alert(`Promotion failed: ${error}`);
    }
  };

  const getStageBadge = (stage: string) => {
    switch (stage) {
      case 'Production':
        return <span className="inline-flex items-center rounded-md bg-green-100 dark:bg-green-900/30 px-2 py-1 text-xs font-medium text-green-800 dark:text-green-400 ring-1 ring-inset ring-green-600/20">Production</span>;
      case 'Staging':
        return <span className="inline-flex items-center rounded-md bg-yellow-100 dark:bg-yellow-900/30 px-2 py-1 text-xs font-medium text-yellow-800 dark:text-yellow-400 ring-1 ring-inset ring-yellow-600/20">Staging</span>;
      case 'Archived':
        return <span className="inline-flex items-center rounded-md bg-gray-100 dark:bg-gray-800 px-2 py-1 text-xs font-medium text-gray-800 dark:text-gray-400 ring-1 ring-inset ring-gray-600/20">Archived</span>;
      default:
        return <span className="inline-flex items-center rounded-md bg-blue-100 dark:bg-blue-900/30 px-2 py-1 text-xs font-medium text-blue-800 dark:text-blue-400 ring-1 ring-inset ring-blue-600/20">{stage}</span>;
    }
  };

  return (
    <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-800">
      <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-800">
        <thead className="bg-gray-50 dark:bg-gray-800/50">
          <tr>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Version</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Stage</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Performance</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Data Version</th>
            <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Created</th>
            <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Actions</th>
          </tr>
        </thead>
        <tbody className="bg-white dark:bg-transparent divide-y divide-gray-200 dark:divide-gray-800">
          {versions.map((v) => (
            <tr key={v.version} className="hover:bg-gray-50 dark:hover:bg-gray-800/50">
              <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900 dark:text-white">v{v.version}</td>
              <td className="px-6 py-4 whitespace-nowrap text-sm">{getStageBadge(v.stage)}</td>
              <td className="px-6 py-4 whitespace-nowrap text-sm">
                {v.metrics ? (
                  <div className="flex flex-col gap-1">
                    {v.metrics.f1_score !== undefined && (
                      <div className="flex items-center gap-2">
                        <span className="text-[10px] text-gray-400 w-8 uppercase font-bold">F1</span>
                        <span className="font-mono text-xs text-indigo-600 dark:text-indigo-400 font-bold">
                          {(v.metrics.f1_score * 100).toFixed(1)}%
                        </span>
                      </div>
                    )}
                    {v.metrics.precision !== undefined && (
                      <div className="flex items-center gap-2">
                        <span className="text-[10px] text-gray-400 w-8 uppercase font-bold">PR</span>
                        <span className="font-mono text-xs text-gray-600 dark:text-gray-300">
                          {(v.metrics.precision * 100).toFixed(1)}%
                        </span>
                      </div>
                    )}
                  </div>
                ) : (
                  <span className="text-gray-400 italic text-xs">No metrics</span>
                )}
              </td>
              <td className="px-6 py-4 whitespace-nowrap">
                <div className="flex items-center gap-2 group cursor-help" title={`Full DVC Hash: ${v.data_hash || 'N/A'}`}>
                  <Database size={14} className="text-gray-400" />
                  <span className="text-xs font-mono text-gray-500 bg-gray-100 dark:bg-gray-800 px-1.5 py-0.5 rounded">
                    {v.data_hash ? v.data_hash.substring(0, 7) : 'legacy'}
                  </span>
                </div>
              </td>
              <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500 dark:text-gray-400">
                {v.creation_timestamp ? new Date(v.creation_timestamp).toLocaleDateString() : 'N/A'}
              </td>
              <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium space-x-2">
                {v.stage !== 'Production' && (
                  <button 
                    onClick={() => handlePromote(v.version, 'Production')}
                    className="text-green-600 dark:text-green-400 hover:text-green-900 dark:hover:text-green-300 inline-flex items-center"
                    title="Promote to Production"
                  >
                    <ShieldCheck className="h-4 w-4" />
                  </button>
                )}
                {v.stage !== 'Staging' && v.stage !== 'Production' && (
                  <button 
                    onClick={() => handlePromote(v.version, 'Staging')}
                    className="text-amber-600 dark:text-amber-400 hover:text-amber-900 dark:hover:text-amber-300 inline-flex items-center"
                    title="Promote to Staging"
                  >
                    <PlayCircle className="h-4 w-4" />
                  </button>
                )}
                {v.stage !== 'Archived' && v.stage === 'Production' && (
                  <button 
                    onClick={() => handlePromote(v.version, 'Archived')}
                    className="text-gray-400 dark:text-gray-500 hover:text-gray-600 dark:hover:text-gray-300 inline-flex items-center"
                    title="Archive"
                  >
                    <Archive className="h-4 w-4" />
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

export default VersionTable;
