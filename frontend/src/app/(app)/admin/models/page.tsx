'use client';

import React, { useState, useEffect } from 'react';
import { RegisteredModel } from '@/types/models';
import { modelService } from '@/services/model.service';
import ModelCard from '@/components/models/ModelCard';
import ValidationStatusCard from '@/components/models/ValidationStatusCard';
import ValidationHistory from '@/components/models/ValidationHistory';
import RetrainingProgressBar from '@/components/models/RetrainingProgressBar';
import { Loader2, RefreshCcw } from 'lucide-react';

export default function ModelRegistryPage() {
  const [models, setModels] = useState<RegisteredModel[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchModels = async () => {
    setModels([]);
    setLoading(true);
    try {
      const data = await modelService.getModels();
      setModels(data);
    } catch (error) {
      console.error('Failed to fetch models', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchModels();
  }, []);

  return (
    <div className="container mx-auto py-8 px-4">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">Model Registry</h1>
          <p className="text-gray-500 dark:text-gray-400 mt-1">
            Manage ML model lifecycles, versions, and production promotions.
          </p>
        </div>
        <button 
          onClick={fetchModels}
          className="inline-flex items-center px-4 py-2 border border-gray-300 dark:border-gray-700 shadow-sm text-sm font-medium rounded-md text-gray-700 dark:text-gray-200 bg-white dark:bg-gray-800 hover:bg-gray-50 dark:hover:bg-gray-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
        >
          <RefreshCcw className="mr-2 h-4 w-4" />
          Refresh
        </button>
      </div>

      <RetrainingProgressBar />

      <div className="mb-8">
        <ValidationStatusCard />
      </div>

      {loading ? (
        <div className="flex flex-col items-center justify-center py-12">
          <Loader2 className="h-12 w-12 animate-spin text-indigo-600 mb-4" />
          <p className="text-gray-500 dark:text-gray-400 font-medium">Loading registered models...</p>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-6">
            {models.length === 0 ? (
              <div className="text-center py-12 border-2 border-dashed border-gray-300 dark:border-gray-700 rounded-lg bg-gray-50 dark:bg-gray-900/50">
                <p className="text-gray-500 dark:text-gray-400 text-lg">No registered models found in MLflow.</p>
              </div>
            ) : (
              models.map((model) => (
                <ModelCard key={model.name} model={model} />
              ))
            )}
          </div>

          <ValidationHistory />
        </>
      )}
    </div>
  );
}
