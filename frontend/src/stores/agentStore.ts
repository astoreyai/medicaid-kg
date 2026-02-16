import { create } from 'zustand';

interface ToolResult {
  columns?: string[];
  rows?: Record<string, unknown>[];
  row_count?: number;
  truncated?: boolean;
  error?: string;
  summary?: string;
}

export interface Message {
  id: string;
  type: 'user' | 'assistant' | 'tool_use' | 'tool_result' | 'error';
  content: string;
  toolName?: string;
  toolResult?: ToolResult;
  timestamp: number;
}

interface AgentState {
  messages: Message[];
  persona: string;
  loading: boolean;
  personas: Record<string, any>;

  addMessage: (msg: Omit<Message, 'id' | 'timestamp'>) => void;
  setPersona: (persona: string) => void;
  setLoading: (loading: boolean) => void;
  setPersonas: (personas: Record<string, any>) => void;
  clearMessages: () => void;
}

export const useAgentStore = create<AgentState>((set) => ({
  messages: [],
  persona: 'medical_informaticist',
  loading: false,
  personas: {},

  addMessage: (msg) =>
    set((state) => ({
      messages: [
        ...state.messages,
        { ...msg, id: crypto.randomUUID(), timestamp: Date.now() },
      ],
    })),
  setPersona: (persona) => set({ persona }),
  setLoading: (loading) => set({ loading }),
  setPersonas: (personas) => set({ personas }),
  clearMessages: () => set({ messages: [] }),
}));
