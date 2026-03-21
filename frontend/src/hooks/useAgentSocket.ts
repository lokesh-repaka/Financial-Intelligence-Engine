import { useState, useEffect, useCallback, useRef } from 'react';

interface AgentThought {
  transaction_id: string;
  step_type: 'thought' | 'action' | 'observation';
  content: string;
}

export function useAgentSocket(tenantId: string | undefined) {
  const [thoughts, setThoughts] = useState<AgentThought[]>([]);
  const [status, setStatus] = useState<'idle' | 'connecting' | 'connected' | 'analyzing' | 'complete' | 'error'>('idle');
  const [error, setError] = useState<string | null>(null);
  const socketRef = useRef<WebSocket | null>(null);

  const connect = useCallback(() => {
    if (!tenantId || socketRef.current?.readyState === WebSocket.OPEN) return;

    setStatus('connecting');
    const wsUrl = `${process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000'}/api/v1/pipeline/ws/${tenantId}`;
    const ws = new WebSocket(wsUrl);

    ws.onopen = () => {
      setStatus('connected');
      setError(null);
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      
      if (data.type === 'complete') {
        setStatus('complete');
      } else if (data.type === 'error') {
        setStatus('error');
        setError(data.content);
      } else if (data.step_type) {
        setStatus('analyzing');
        setThoughts((prev) => [...prev, data as AgentThought]);
      }
    };

    ws.onclose = () => {
      if (status !== 'complete' && status !== 'error') {
        setStatus('idle');
      }
    };

    ws.onerror = () => {
      setStatus('error');
      setError('WebSocket connection error');
    };

    socketRef.current = ws;
  }, [tenantId, status]);

  const analyze = useCallback((transactionIds: string[], dryRun: boolean = false) => {
    if (socketRef.current?.readyState !== WebSocket.OPEN) {
      setError('Not connected to real-time analysis server');
      return;
    }

    setThoughts([]);
    setStatus('analyzing');
    socketRef.current.send(JSON.stringify({
      action: 'analyze',
      transaction_ids: transactionIds,
      dry_run: dryRun
    }));
  }, []);

  const disconnect = useCallback(() => {
    socketRef.current?.close();
    socketRef.current = null;
    setStatus('idle');
  }, []);

  useEffect(() => {
    return () => {
      socketRef.current?.close();
    };
  }, []);

  return { thoughts, status, error, connect, analyze, disconnect };
}
