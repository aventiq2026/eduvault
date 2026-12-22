import React, { useEffect, useRef, useState } from 'react';
import { Bot, MessageSquare, Send, Sparkles, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

const DEFAULT_SUGGESTIONS: Record<string, string[]> = {
  institution_admin: [
    'How do I delegate course allocation to HODs?',
    'How do staff (HOD, Lecturer, Exam Officer) sign in?',
    'How do I edit or fix a course code?',
  ],
  hod: [
    'How do I allocate a course to a lecturer?',
    'How do I create a lecturer account?',
    'How do I review submitted results?',
  ],
  registrar: [
    'How do I approve and publish results?',
    'How do I issue an official transcript?',
  ],
  exam_officer: [
    'How do I review submitted results?',
    'How do I check missing score anomalies?',
  ],
  lecturer: [
    'How do I enter or bulk-upload student scores?',
    'How do I submit results for review?',
  ],
  student: [
    'How do I share my transcript with an employer?',
    'How do I link a parent or guardian?',
  ],
  parent: [
    "How do I link my ward's account?",
    "Why can't I download a ward's report?",
  ],
  employer: [
    "How do I request verification of a candidate's credential?",
    'How does public QR/PDF verification work?',
  ],
};

export function AssistantWidget({ activeTab }: { activeTab?: string }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState<'builtin' | 'llm'>('builtin');
  const [suggestions, setSuggestions] = useState<string[]>(
    DEFAULT_SUGGESTIONS[user?.role || ''] || ['How does EDUVAULT work?', 'How does transcript verification work?']
  );
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: 'assistant',
      content: `Hi${user?.full_name ? `, ${user.full_name.split(' ')[0]}` : ''}! I'm the EDUVAULT Assistant. Ask me anything about your ${
        (user?.role || 'portal').replace('_', ' ')
      } workflow.`,
    },
  ]);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, open]);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;

    const nextMessages: ChatMessage[] = [...messages, { role: 'user', content: trimmed }];
    setMessages(nextMessages);
    setInput('');
    setLoading(true);
    try {
      const res = await apiRequest<{ reply: string; mode: 'builtin' | 'llm'; suggestions: string[] }>('/assistant/chat', {
        method: 'POST',
        body: JSON.stringify({
          message: trimmed,
          history: nextMessages.slice(-6),
          current_tab: activeTab,
        }),
      });
      setMessages((prev) => [...prev, { role: 'assistant', content: res.reply }]);
      setMode(res.mode);
      if (Array.isArray(res.suggestions) && res.suggestions.length > 0) {
        setSuggestions(res.suggestions);
      }
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: err?.message || 'Unable to reach the assistant right now.' },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed bottom-5 right-5 z-50">
      {open ? (
        <div className="w-[360px] max-w-[calc(100vw-2rem)] rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-2xl flex flex-col overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 bg-royal-600 text-white">
            <div className="flex items-center gap-2">
              <Bot className="h-5 w-5" />
              <div>
                <p className="text-sm font-bold leading-tight">EDUVAULT Assistant</p>
                <p className="text-[10px] text-white/80 flex items-center gap-1">
                  <Sparkles className="h-3 w-3" />
                  {mode === 'llm' ? 'AI-Powered' : 'Built-in Workflow Guide'}
                </p>
              </div>
            </div>
            <button
              type="button"
              aria-label="Close Assistant"
              onClick={() => setOpen(false)}
              className="rounded-lg p-1 hover:bg-white/15"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="h-80 overflow-y-auto p-3.5 space-y-3 text-xs">
            {messages.map((m, idx) => (
              <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div
                  className={`max-w-[85%] rounded-xl px-3 py-2 whitespace-pre-line leading-relaxed ${
                    m.role === 'user'
                      ? 'bg-royal-600 text-white'
                      : 'bg-slate-100 dark:bg-slate-800 text-slate-800 dark:text-slate-100'
                  }`}
                >
                  {m.content}
                </div>
              </div>
            ))}
            {loading && (
              <div className="flex justify-start">
                <div className="rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 text-slate-500">Thinking...</div>
              </div>
            )}
            <div ref={endRef} />
          </div>

          {suggestions.length > 0 && (
            <div className="px-3 pb-2 flex flex-wrap gap-1.5 border-t border-slate-100 dark:border-slate-800 pt-2">
              {suggestions.slice(0, 3).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => sendMessage(s)}
                  className="text-[11px] rounded-full border border-slate-200 dark:border-slate-700 px-2.5 py-1 text-slate-600 dark:text-slate-300 hover:border-royal-500 hover:text-royal-600 dark:hover:text-royal-400 text-left"
                >
                  {s}
                </button>
              ))}
            </div>
          )}

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(input);
            }}
            className="flex items-center gap-2 border-t border-slate-200 dark:border-slate-800 p-2.5"
          >
            <input
              type="text"
              className="input py-1.5 text-xs flex-1"
              placeholder="Ask about EDUVAULT..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              aria-label="Send"
              className="btn-primary p-2"
            >
              <Send className="h-3.5 w-3.5" />
            </button>
          </form>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="flex items-center gap-2 rounded-full bg-royal-600 hover:bg-royal-700 text-white px-4 py-2.5 text-xs font-bold shadow-lg transition"
        >
          <MessageSquare className="h-4 w-4" />
          Assistant
        </button>
      )}
    </div>
  );
}
