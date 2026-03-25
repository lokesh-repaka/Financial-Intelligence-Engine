"use client";

import React, { useState, useRef, useEffect } from 'react';
import { ChatMessage } from '@/components/ai/ChatMessage';
import { SQLPreview } from '@/components/ai/SQLPreview';
import { apiPost } from '@/services/api';
import { toast, Toaster } from 'react-hot-toast';
import { 
  FileText, Lightbulb, Database, Send, Loader2, 
  Sparkles, ArrowRight, Search, BookOpen, Wrench,
  TrendingUp, Users, ShieldAlert, BarChart3, HelpCircle
} from 'lucide-react';

// ─── Types ──────────────────────────────────────────────────────────────────
type AgentMode = 'data' | 'contracts' | 'remediation';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  sql?: string;
  count?: number;
  results?: any[];
  intent?: string;
  evidence?: any[];
  playbook?: any;
  mode?: AgentMode;
}

interface ModeConfig {
  id: AgentMode;
  label: string;
  icon: React.ElementType;
  color: string;
  bgColor: string;
  borderColor: string;
  hoverBg: string;
  activeBg: string;
  activeText: string;
  ringColor: string;
  placeholder: string;
  description: string;
  suggestions: { text: string; icon: React.ElementType }[];
}

// ─── Mode Configurations ───────────────────────────────────────────────────
const MODES: ModeConfig[] = [
  {
    id: 'data',
    label: 'Ask Your Data',
    icon: Database,
    color: 'text-blue-500',
    bgColor: 'bg-blue-500',
    borderColor: 'border-blue-200 dark:border-blue-800',
    hoverBg: 'hover:bg-blue-50 dark:hover:bg-blue-900/20',
    activeBg: 'bg-blue-50 dark:bg-blue-900/30',
    activeText: 'text-blue-700 dark:text-blue-300',
    ringColor: 'ring-blue-500',
    placeholder: 'e.g. "Show me the top 10 vendors by total spend this month"',
    description: 'Query your transaction data, anomalies, and risk metrics using natural language.',
    suggestions: [
      { text: 'Top vendors by risk score', icon: TrendingUp },
      { text: 'High risk anomalies this week', icon: ShieldAlert },
      { text: 'Total spend by department', icon: BarChart3 },
      { text: 'Users with most flagged transactions', icon: Users },
    ],
  },
  {
    id: 'contracts',
    label: 'Search Contracts',
    icon: BookOpen,
    color: 'text-emerald-500',
    bgColor: 'bg-emerald-500',
    borderColor: 'border-emerald-200 dark:border-emerald-800',
    hoverBg: 'hover:bg-emerald-50 dark:hover:bg-emerald-900/20',
    activeBg: 'bg-emerald-50 dark:bg-emerald-900/30',
    activeText: 'text-emerald-700 dark:text-emerald-300',
    ringColor: 'ring-emerald-500',
    placeholder: 'e.g. "What are the billing terms in our AWS contract?"',
    description: 'Search your uploaded contracts and retrieve exact clause references.',
    suggestions: [
      { text: 'Late payment penalties for Amazon', icon: FileText },
      { text: 'Billing cycle for ERP contracts', icon: Search },
      { text: 'SLA terms for cloud services', icon: FileText },
      { text: 'Auto-renewal clauses', icon: HelpCircle },
    ],
  },
  {
    id: 'remediation',
    label: 'Get Advice',
    icon: Wrench,
    color: 'text-purple-500',
    bgColor: 'bg-purple-500',
    borderColor: 'border-purple-200 dark:border-purple-800',
    hoverBg: 'hover:bg-purple-50 dark:hover:bg-purple-900/20',
    activeBg: 'bg-purple-50 dark:bg-purple-900/30',
    activeText: 'text-purple-700 dark:text-purple-300',
    ringColor: 'ring-purple-500',
    placeholder: 'e.g. "How do I handle a duplicate invoice error?"',
    description: 'Get step-by-step remediation guidance for billing issues.',
    suggestions: [
      { text: 'How to resolve duplicate invoices', icon: Lightbulb },
      { text: 'Steps for contract overage dispute', icon: Wrench },
      { text: 'Vendor pricing mismatch process', icon: Lightbulb },
      { text: 'Escalation path for large anomalies', icon: ShieldAlert },
    ],
  },
];

// ─── Main Page ─────────────────────────────────────────────────────────────
export default function CopilotPage() {
  const [activeMode, setActiveMode] = useState<AgentMode>('data');
  const [messages, setMessages] = useState<Record<AgentMode, Message[]>>({
    data: [],
    contracts: [],
    remediation: [],
  });
  const [isLoading, setIsLoading] = useState(false);
  const [input, setInput] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const currentMode = MODES.find(m => m.id === activeMode)!;
  const currentMessages = messages[activeMode];

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [currentMessages]);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${textareaRef.current.scrollHeight}px`;
    }
  }, [input]);

  // Focus input when switching modes
  useEffect(() => {
    textareaRef.current?.focus();
  }, [activeMode]);

  const handleSendMessage = async (content: string) => {
    if (!content.trim() || isLoading) return;

    const userMessage: Message = { role: 'user', content, mode: activeMode };
    setMessages(prev => ({
      ...prev,
      [activeMode]: [...prev[activeMode], userMessage],
    }));
    setInput('');
    setIsLoading(true);

    try {
      const response = await apiPost<any>('/copilot/chat', {
        question: content,
        history: currentMessages.slice(-5).map(m => ({ role: m.role, content: m.content })),
      });

      if (response.success && response.data) {
        const assistantMessage: Message = {
          role: 'assistant',
          content: response.data.answer,
          sql: response.data.sql_used !== 'N/A' ? response.data.sql_used : undefined,
          count: response.data.total_count,
          results: response.data.results_preview,
          intent: response.data.intent,
          evidence: response.data.evidence,
          playbook: response.data.playbook,
          mode: activeMode,
        };
        setMessages(prev => ({
          ...prev,
          [activeMode]: [...prev[activeMode], assistantMessage],
        }));
      } else {
        throw new Error(response.error?.message || 'Failed to get response');
      }
    } catch (err: any) {
      toast.error(err.message || 'Connection error');
      const errorMessage: Message = {
        role: 'assistant',
        content: "I'm sorry, I encountered an error processing your request. Please try again.",
        mode: activeMode,
      };
      setMessages(prev => ({
        ...prev,
        [activeMode]: [...prev[activeMode], errorMessage],
      }));
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage(input);
    }
  };

  const handleSuggestionClick = (text: string) => {
    handleSendMessage(text);
  };

  return (
    <main className="flex flex-col h-screen bg-gray-50 dark:bg-black">
      <Toaster position="top-right" />

      {/* ── Header + Tab Bar ────────────────────────────────────── */}
      <header className="bg-white dark:bg-gray-900 border-b border-gray-200 dark:border-gray-800">
        <div className="px-6 pt-5 pb-0">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-500 via-purple-500 to-emerald-500 flex items-center justify-center shadow-lg">
                <Sparkles className="text-white" size={18} />
              </div>
              <div>
                <h1 className="text-lg font-bold tracking-tight">AI Copilot</h1>
                <p className="text-[10px] text-gray-400 font-medium tracking-wide">Multi-Agent Intelligence System</p>
              </div>
            </div>
          </div>

          {/* Tab Bar */}
          <div className="flex gap-1 -mb-px">
            {MODES.map((mode) => {
              const isActive = activeMode === mode.id;
              const Icon = mode.icon;
              const msgCount = messages[mode.id].length;
              return (
                <button
                  key={mode.id}
                  id={`tab-${mode.id}`}
                  onClick={() => setActiveMode(mode.id)}
                  className={`
                    group relative flex items-center gap-2 px-4 py-3 text-sm font-semibold rounded-t-xl transition-all duration-200
                    ${isActive 
                      ? `${mode.activeBg} ${mode.activeText} border-t-2 ${mode.borderColor} border-x ${mode.borderColor} border-b-0 bg-gray-50 dark:bg-black`
                      : `text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 ${mode.hoverBg} border-t-2 border-transparent`
                    }
                  `}
                >
                  <Icon size={16} className={isActive ? mode.color : ''} />
                  <span>{mode.label}</span>
                  {msgCount > 0 && (
                    <span className={`
                      ml-1 text-[10px] font-bold px-1.5 py-0.5 rounded-full
                      ${isActive 
                        ? `${mode.bgColor} text-white` 
                        : 'bg-gray-200 dark:bg-gray-700 text-gray-500 dark:text-gray-400'
                      }
                    `}>
                      {msgCount}
                    </span>
                  )}
                  {isActive && (
                    <span className="absolute bottom-0 left-0 right-0 h-0.5 bg-gray-50 dark:bg-black" />
                  )}
                </button>
              );
            })}
          </div>
        </div>
      </header>

      {/* ── Chat Area ───────────────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto">
        <div className="max-w-4xl mx-auto pb-40">
          
          {/* Empty State — shown when no messages */}
          {currentMessages.length === 0 && !isLoading && (
            <div className="flex flex-col items-center justify-center pt-16 px-6">
              {/* Mode Icon */}
              <div className={`w-16 h-16 rounded-2xl ${currentMode.bgColor} bg-opacity-10 dark:bg-opacity-20 flex items-center justify-center mb-5`}>
                <currentMode.icon size={28} className={currentMode.color} />
              </div>
              
              <h2 className="text-xl font-bold text-gray-800 dark:text-gray-100 mb-2">
                {currentMode.label}
              </h2>
              <p className="text-sm text-gray-500 dark:text-gray-400 text-center max-w-md mb-8">
                {currentMode.description}
              </p>

              {/* Suggestion Chips */}
              <div className="w-full max-w-lg">
                <p className="text-[10px] text-gray-400 font-bold uppercase tracking-widest mb-3 text-center">
                  Try asking
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {currentMode.suggestions.map((suggestion, idx) => {
                    const SIcon = suggestion.icon;
                    return (
                      <button
                        key={idx}
                        id={`suggestion-${activeMode}-${idx}`}
                        onClick={() => handleSuggestionClick(suggestion.text)}
                        className={`
                          group flex items-center gap-3 px-4 py-3 rounded-xl text-left text-sm
                          bg-white dark:bg-gray-900 border ${currentMode.borderColor}
                          ${currentMode.hoverBg} hover:shadow-md
                          transition-all duration-200
                        `}
                      >
                        <SIcon size={16} className={`${currentMode.color} opacity-60 group-hover:opacity-100 transition-opacity`} />
                        <span className="flex-1 text-gray-600 dark:text-gray-300 group-hover:text-gray-900 dark:group-hover:text-white transition-colors">
                          {suggestion.text}
                        </span>
                        <ArrowRight size={14} className="text-gray-300 dark:text-gray-600 group-hover:translate-x-0.5 transition-transform" />
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* Messages */}
          {currentMessages.map((msg, idx) => (
            <div key={idx}>
              <ChatMessage role={msg.role} content={msg.content} />

              {msg.role === 'assistant' && (
                <div className="px-6 md:px-20 pb-6 space-y-4">

                  {/* Evidence (Fact RAG) */}
                  {msg.evidence && msg.evidence.length > 0 && (
                    <div className="space-y-2 animate-in fade-in duration-300">
                      <div className="flex items-center gap-2 text-emerald-500 text-[10px] font-black uppercase tracking-widest">
                        <FileText size={14} /> Referenced Contract Clauses
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        {msg.evidence.map((e, i) => (
                          <div key={i} className="p-4 rounded-xl bg-emerald-50/60 dark:bg-emerald-900/10 border border-emerald-200 dark:border-emerald-900/40">
                            <div className="font-bold text-emerald-700 dark:text-emerald-400 text-xs mb-1.5">{e.title}</div>
                            <p className="text-gray-600 dark:text-gray-400 text-[11px] leading-relaxed italic">"{e.text}"</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Playbook (Solver RAG) */}
                  {msg.playbook && (
                    <div className="space-y-2 animate-in fade-in duration-300">
                      <div className="flex items-center gap-2 text-purple-500 text-[10px] font-black uppercase tracking-widest">
                        <Lightbulb size={14} /> Recommended Remediation
                      </div>
                      <div className="p-4 rounded-xl bg-purple-50/60 dark:bg-purple-900/10 border border-purple-200 dark:border-purple-900/40">
                        <div className="font-bold text-purple-700 dark:text-purple-400 text-xs mb-2">{msg.playbook.type}</div>
                        <p className="text-xs text-purple-900/80 dark:text-purple-300/80 mb-3">{msg.playbook.description}</p>
                        <div className="space-y-2">
                          {msg.playbook.steps.map((s: string, i: number) => (
                            <div key={i} className="flex gap-3 text-xs text-purple-800 dark:text-purple-400">
                              <span className="shrink-0 w-5 h-5 rounded-full bg-purple-200 dark:bg-purple-800 flex items-center justify-center text-[10px] font-black text-purple-600 dark:text-purple-300">
                                {i + 1}
                              </span>
                              <span className="pt-0.5">{s}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  )}

                  {/* SQL & Data Results */}
                  {msg.sql && (
                    <div className="space-y-4 animate-in fade-in duration-300">
                      <div className="flex items-center gap-2 text-blue-500 text-[10px] font-black uppercase tracking-widest pt-2">
                        <Database size={14} /> Data Retrieval
                      </div>
                      <SQLPreview sql={msg.sql} rowCount={msg.count || 0} />

                      {msg.results && msg.results.length > 0 && (
                        <div className="overflow-hidden border border-gray-200 dark:border-gray-700 rounded-xl bg-white dark:bg-gray-900 shadow-sm">
                          <div className="overflow-x-auto">
                            <table className="w-full text-[11px] text-left">
                              <thead className="bg-gray-50 dark:bg-gray-800 text-gray-400 font-bold uppercase border-b border-gray-200 dark:border-gray-700">
                                <tr>
                                  {Object.keys(msg.results[0]).slice(0, 6).map(key => (
                                    <th key={key} className="px-4 py-2.5 tracking-wider">{key}</th>
                                  ))}
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                                {msg.results.map((row, i) => (
                                  <tr key={i} className="hover:bg-blue-50/30 dark:hover:bg-blue-900/10 transition-colors">
                                    {Object.values(row).slice(0, 6).map((val: any, j) => (
                                      <td key={j} className="px-4 py-2.5 truncate max-w-[140px] text-gray-600 dark:text-gray-300">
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
              )}
            </div>
          ))}

          {/* Loading State */}
          {isLoading && (
            <div className="p-6 flex gap-4">
              <div className={`w-8 h-8 rounded-lg ${currentMode.bgColor} bg-opacity-20 flex items-center justify-center`}>
                <Loader2 size={16} className={`${currentMode.color} animate-spin`} />
              </div>
              <div className="flex-1 space-y-2 pt-1">
                <div className="flex items-center gap-2">
                  <p className="text-xs font-bold text-gray-400 uppercase tracking-widest">
                    {activeMode === 'data' && 'Querying your database...'}
                    {activeMode === 'contracts' && 'Searching contract documents...'}
                    {activeMode === 'remediation' && 'Finding remediation steps...'}
                  </p>
                </div>
                <div className="space-y-2 animate-pulse">
                  <div className="h-2 w-3/4 bg-gray-200 dark:bg-gray-800 rounded" />
                  <div className="h-2 w-1/2 bg-gray-100 dark:bg-gray-900 rounded" />
                </div>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* ── Input Area ──────────────────────────────────────────── */}
      <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-gray-50 via-gray-50 to-transparent dark:from-black dark:via-black dark:to-transparent pt-10 pb-0 pointer-events-none" style={{ marginLeft: '256px' }}>
        <div className="pointer-events-auto px-6 pb-4">
          <div className="max-w-4xl mx-auto">
            {/* Mode indicator pill */}
            <div className="flex justify-center mb-2">
              <span className={`
                inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[10px] font-bold uppercase tracking-widest
                ${currentMode.activeBg} ${currentMode.activeText} border ${currentMode.borderColor}
              `}>
                <currentMode.icon size={12} />
                {currentMode.label}
              </span>
            </div>

            {/* Input box */}
            <form 
              onSubmit={(e) => { e.preventDefault(); handleSendMessage(input); }} 
              className={`
                relative bg-white dark:bg-gray-900 rounded-2xl border-2 shadow-lg
                transition-all duration-200
                ${input.trim() ? currentMode.borderColor : 'border-gray-200 dark:border-gray-700'}
                focus-within:${currentMode.borderColor} focus-within:shadow-xl
              `}
            >
              <textarea
                ref={textareaRef}
                id="copilot-input"
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder={currentMode.placeholder}
                className="w-full pl-5 pr-14 py-4 bg-transparent outline-none resize-none max-h-32 text-sm text-gray-700 dark:text-gray-200 placeholder:text-gray-400 dark:placeholder:text-gray-500 rounded-2xl"
              />
              <button
                type="submit"
                id="copilot-send"
                disabled={!input.trim() || isLoading}
                className={`
                  absolute right-3 bottom-3 p-2.5 rounded-xl text-white transition-all duration-200
                  disabled:opacity-30 disabled:cursor-not-allowed
                  ${currentMode.bgColor} hover:opacity-90 hover:shadow-md
                `}
              >
                {isLoading ? <Loader2 size={18} className="animate-spin" /> : <Send size={18} />}
              </button>
            </form>
            <p className="mt-2 text-[10px] text-center text-gray-400 font-medium tracking-wide">
              AI may generate inaccurate results. Always verify important findings.
            </p>
          </div>
        </div>
      </div>
    </main>
  );
}
