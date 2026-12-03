import { create } from "zustand";

export type Me = {
  id: number
  email: string
  role: string
  program_id: number | null
  program_code: string | null
  program_title: string | null
}

type AuthState = {
  me: Me | null;
  setMe: (me: Me | null) => void;
};

export const useAuthStore = create<AuthState>((set) => ({
  me: null,
  setMe: (me) => set({ me }),
}));
