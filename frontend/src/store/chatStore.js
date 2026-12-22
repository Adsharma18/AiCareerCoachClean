// chatStore.js - Global state using Zustand

import { create } from 'zustand';

// Generate a random session ID (UUID-like) once per browser session
function generateSessionId() {
  return 'session-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 9);
}

export const useChatStore = create((set) => ({
  messages: [],
  goal: '',
  sessionId: generateSessionId(),   // unique ID for this chat session

  addMessage: (message) =>
    set((state) => ({
      messages: [...state.messages, message],
    })),

  setGoal: (goal) => set({ goal }),

  // Reset chat and generate a fresh session ID for the new conversation
  reset: () => set({ messages: [], goal: '', sessionId: generateSessionId() }),
}));
