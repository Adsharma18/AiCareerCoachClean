// useChat.js - API call hook using TanStack Query

import { useMutation } from '@tanstack/react-query';
import { sendChatMessage } from '../services/api';
import { useAuthStore } from '../store/authStore';

export const useChat = () => {
  const token = useAuthStore((s) => s.token);

  return useMutation({
    // Inject the auth token into every chat request automatically
    mutationFn: ({ session_id, message }) =>
      sendChatMessage({ session_id, message, token }),
  });
};
