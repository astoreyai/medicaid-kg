import { useState, useRef, useEffect, useCallback } from 'react';
import { useAgentStore } from '../../stores/agentStore';
import { agentApi } from '../../api/client';
import PersonaSelector from './PersonaSelector';

interface AgentChatProps {
  onClose: () => void;
}

export default function AgentChat({ onClose }: AgentChatProps) {
  const { messages, persona, loading, addMessage, setLoading, clearMessages } = useAgentStore();
  const [input, setInput] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Load personas on mount
  useEffect(() => {
    agentApi.personas().then((p) => useAgentStore.getState().setPersonas(p));
  }, []);

  const handleSubmit = useCallback(async () => {
    if (!input.trim() || loading) return;

    const query = input.trim();
    setInput('');
    addMessage({ type: 'user', content: query });
    setLoading(true);

    try {
      for await (const chunk of agentApi.query(query, persona)) {
        if (chunk.type === 'text') {
          addMessage({ type: 'assistant', content: chunk.content });
        } else if (chunk.type === 'tool_use') {
          addMessage({
            type: 'tool_use',
            content: `Using ${chunk.content.tool}...`,
            toolName: chunk.content.tool,
          });
        } else if (chunk.type === 'tool_result') {
          addMessage({
            type: 'tool_result',
            content: JSON.stringify(chunk.content.result, null, 2).slice(0, 500),
            toolName: chunk.content.tool,
            toolResult: chunk.content.result,
          });
        } else if (chunk.type === 'error') {
          addMessage({ type: 'error', content: chunk.content });
        }
      }
    } catch (err: unknown) {
      addMessage({ type: 'error', content: err instanceof Error ? err.message : String(err) });
    } finally {
      setLoading(false);
    }
  }, [input, persona, loading, addMessage, setLoading]);

  return (
    <div className="w-96 bg-slate-900 border-l border-slate-700 flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-slate-700">
        <h3 className="text-sm font-bold text-white">Agent</h3>
        <div className="flex gap-2">
          <button
            onClick={clearMessages}
            className="text-[10px] text-slate-500 hover:text-white"
          >
            Clear
          </button>
          <button
            onClick={onClose}
            className="text-slate-500 hover:text-white"
          >
            &times;
          </button>
        </div>
      </div>

      <PersonaSelector />

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-3 space-y-3">
        {messages.length === 0 && (
          <div className="text-center text-slate-500 text-xs py-8">
            Ask questions about the Medicaid dataset.
            <br />
            Try: "What is the top immunotherapy drug by spending in Texas?"
          </div>
        )}

        {messages.map((msg) => (
          <div key={msg.id}>
            {msg.type === 'user' && (
              <div className="flex justify-end">
                <div className="bg-blue-600 text-white px-3 py-1.5 rounded-lg text-xs max-w-[85%]">
                  {msg.content}
                </div>
              </div>
            )}
            {msg.type === 'assistant' && (
              <div className="bg-slate-800 text-slate-200 px-3 py-1.5 rounded-lg text-xs max-w-[85%] whitespace-pre-wrap">
                {msg.content}
              </div>
            )}
            {msg.type === 'tool_use' && (
              <div className="text-[10px] text-purple-400 px-2 py-0.5 bg-purple-900/20 rounded">
                {msg.content}
              </div>
            )}
            {msg.type === 'tool_result' && (
              <div className="text-[10px] text-slate-500 px-2 py-0.5 bg-slate-800/50 rounded font-mono max-h-32 overflow-y-auto">
                {msg.content}
              </div>
            )}
            {msg.type === 'error' && (
              <div className="text-[10px] text-red-400 px-2 py-0.5 bg-red-900/20 rounded">
                {msg.content}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="text-slate-400 text-xs animate-pulse">Thinking...</div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="p-3 border-t border-slate-700">
        <div className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSubmit()}
            placeholder="Ask about the data..."
            className="flex-1 bg-slate-800 border border-slate-700 rounded px-3 py-1.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-purple-500"
            disabled={loading}
          />
          <button
            onClick={handleSubmit}
            disabled={loading}
            className="px-3 py-1.5 bg-purple-600 text-white text-xs rounded hover:bg-purple-500 disabled:opacity-50"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}
