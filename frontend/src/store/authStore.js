// authStore.js — global authentication state using Zustand
// Persists token and user info to localStorage so sessions survive page refresh.

import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export const useAuthStore = create(
  persist(
    (set, get) => ({
      token: null,
      user: null,       // { name, email }
      isLoggedIn: false,

      setAuth: (token, user) =>
        set({ token, user, isLoggedIn: true }),

      logout: () =>
        set({ token: null, user: null, isLoggedIn: false }),

      getToken: () => get().token,
    }),
    {
      name: 'auth-storage',   // localStorage key
      partialize: (state) => ({
        token: state.token,
        user: state.user,
        isLoggedIn: state.isLoggedIn,
      }),
    }
  )
);
