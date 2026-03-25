import React from 'react';
import { 
  CheckCircle2, 
  AlertCircle, 
  Loader2, 
  BrainCircuit, 
  Activity,
  TrendingUp
} from 'lucide-react';

interface ModelReadinessStatusProps {
  status: {
    isolation_forest: string;
    autoencoder: string;
    lstm: string;
  } | null;
  loading?: boolean;
}

export const ModelReadinessStatus: React.FC<ModelReadinessStatusProps> = ({ status, loading }) => {
  if (loading) {
    return (
      <div className="flex items-center gap-2 text-sm text-gray-500 animate-pulse">
        <Loader2 className="h-4 w-4 animate-spin" />
        <span>Validating neural engines...</span>
      </div>
    );
  }

  if (!status) return null;

  const getStatusIcon = (val: string) => {
    switch (val) {
      case 'tenant':
        return <CheckCircle2 className="h-4 w-4 text-green-500" />;
      case 'foundation':
        return <BrainCircuit className="h-4 w-4 text-indigo-500" />;
      default:
        return <AlertCircle className="h-4 w-4 text-amber-500" />;
    }
  };

  const getLabel = (key: string, val: string) => {
    const names: Record<string, string> = {
      isolation_forest: 'Global Outlier',
      autoencoder: 'Behavioral DL',
      lstm: 'Time-Series'
    };
    
    const statusLabels: Record<string, string> = {
      tenant: 'Custom-Trained',
      foundation: 'Foundation',
      unavailable: 'Unavailable'
    };

    return (
      <div className="flex flex-col">
        <span className="text-[10px] uppercase font-bold text-gray-400 tracking-tight">{names[key]}</span>
        <span className={`text-xs font-medium ${val === 'unavailable' ? 'text-amber-600' : 'text-gray-700 dark:text-gray-200'}`}>
          {statusLabels[val]}
        </span>
      </div>
    );
  };

  return (
    <div className="bg-gray-50 dark:bg-gray-800/50 rounded-xl p-3 border border-gray-100 dark:border-gray-700/50">
      <div className="flex items-center gap-2 mb-3 px-1">
        <Activity className="h-3.5 w-3.5 text-indigo-600" />
        <span className="text-[11px] font-bold uppercase tracking-wider text-indigo-600">Model Readiness</span>
      </div>
      
      <div className="grid grid-cols-3 gap-4">
        {Object.entries(status).map(([key, val]) => (
          <div key={key} className="flex items-center gap-2.5">
            <div className={`p-1.5 rounded-lg ${
              val === 'tenant' ? 'bg-green-100 dark:bg-green-900/20' : 
              val === 'foundation' ? 'bg-indigo-100 dark:bg-indigo-900/20' : 
              'bg-amber-100 dark:bg-amber-900/20'
            }`}>
              {getStatusIcon(val)}
            </div>
            {getLabel(key, val)}
          </div>
        ))}
      </div>
    </div>
  );
};
