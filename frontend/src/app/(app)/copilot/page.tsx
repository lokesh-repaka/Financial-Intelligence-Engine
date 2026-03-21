"use client";

import React, { useState, useRef, useEffect } from 'react';
import { ChatMessage } from '@/components/ai/ChatMessage';
import { ChatInput } from '@/components/ai/ChatInput';
import { SQLPreview } from '@/components/ai/SQLPreview';
import { apiPost } from '@/services/api';
import { toast, Toaster } from 'react-hot-toast';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  sql?: string;
  count?: number;
  results?: any[];
}

export default function CopilotPage() {
  const [messages, setMessages] = useState<Message[]>([
    { 
      role: 'assistant', 
      content: 'Hello! I am your Financial AI Copilot. I can help you analyze transactions, identify risks, and query your data using natural language.\n\nTry asking something like:\n- "Show me the top 5 vendors by risk score"\n- "What was the total amount at risk last week?"\n- "Find all high risk transactions over $10,000"' 
    }
  ]);
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSendMessage = async (content: string) => {
    const userMessage: Message = { role: 'user', content };
    setMessages(prev => [...prev, userMessage]);
    setIsLoading(true);

    try {
      const response = await apiPost<any>('/copilot/chat', {
        question: content,
        history: messages.slice(-5).map(m => ({ role: m.role, content: m.content }))
      });

      if (response.success && response.data) {
        const assistantMessage: Message = {
          role: 'assistant',
          content: response.data.answer,
          sql: response.data.sql_used,
          count: response.data.total_count,
          results: response.data.results_preview
        };
        setMessages(prev => [...prev, assistantMessage]);
      } else {
        throw new Error(response.error?.message || 'Failed to get response');
      }
    } catch (err: any) {
      toast.error(err.message || 'Connection error');
      const errorMessage: Message = {
        role: 'assistant',
        content: "I'm sorry, I encountered an error while processing your request. Please check your data and try again."
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <main className="flex flex-col h-screen bg-white dark:bg-black">
      <Toaster position="top-right" />
      
      {/* Header */}
      <header className="p-6 border-b border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 flex justify-between items-center">
        <div>
          <h1 className="text-xl font-bold">AI Data Copilot</h1>
          <p className="text-xs text-gray-500 font-medium uppercase tracking-widest">Natural Language Analytics</p>
        </div>
        <div className="px-3 py-1 bg-blue-50 dark:bg-blue-900/20 text-blue-600 dark:text-blue-400 text-[10px] font-black rounded-full border border-blue-100 dark:border-blue-800 uppercase tracking-tighter">
          GPT-4 Enabled
        </div>
      </header>

      {/* Chat Area */}
      <div className="flex-1 overflow-y-auto scrollbar-hide">
        <div className="max-w-4xl mx-auto pb-20">
          {messages.map((msg, idx) => (
            <div key={idx}>
              <ChatMessage role={msg.role} content={msg.content} />
              {msg.role === 'assistant' && msg.sql && (
                <div className="px-6 md:px-20 pb-8 bg-gray-50/50 dark:bg-gray-800/20 space-y-4">
                  <SQLPreview sql={msg.sql} rowCount={msg.count || 0} />
                  
                  {/* Results Preview Table */}
                  {msg.results && msg.results.length > 0 && (
                    <div className="overflow-hidden border border-gray-200 dark:border-gray-700 rounded-xl bg-white dark:bg-gray-900 shadow-sm">
                      <div className="overflow-x-auto">
                        <table className="w-full text-[10px] text-left">
                          <thead className="bg-gray-50 dark:bg-gray-800 text-gray-400 font-bold uppercase border-b border-gray-200 dark:border-gray-700">
                            <tr>
                              {Object.keys(msg.results[0]).slice(0, 5).map(key => (
                                <th key={key} className="px-4 py-2">{key}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                            {msg.results.map((row, i) => (
                              <tr key={i} className="hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors">
                                {Object.values(row).slice(0, 5).map((val: any, j) => (
                                  <td key={j} className="px-4 py-2 truncate max-w-[120px] text-gray-600 dark:text-gray-300">
                                    {String(val)}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
          {isLoading && (
            <div className="p-6 flex gap-4 animate-pulse">
              <div className="w-8 h-8 rounded-lg bg-gray-200 dark:bg-gray-800" />
              <div className="flex-1 space-y-2 pt-2">
                <div className="h-2 w-24 bg-gray-200 dark:bg-gray-800 rounded" />
                <div className="h-2 w-full bg-gray-100 dark:bg-gray-900 rounded" />
                <div className="h-2 w-3/4 bg-gray-100 dark:bg-gray-900 rounded" />
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Input Area */}
      <ChatInput onSend={handleSendMessage} isLoading={isLoading} />
    </main>
  );
}
