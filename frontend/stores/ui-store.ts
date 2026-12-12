import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import type { Locale } from "../providers/app-context";

type UiState = {
  locale: Locale;
  theme: "dark" | "light";
  setLocale: (locale: Locale) => void;
  setTheme: (theme: "dark" | "light") => void;
};
export const useUiStore = create<UiState>()(
  persist(
    (set) => ({
      locale: "en",
      theme: "dark",
      setLocale: (locale) => set({ locale }),
      setTheme: (theme) => set({ theme }),
    }),
    {
      name: "smarttrade-ui-preferences",
      storage: createJSONStorage(() => localStorage),
      skipHydration: true,
      merge: (persisted, current) => {
        const saved = persisted as Partial<UiState>;
        return {
          ...current,
          locale: saved.locale === "km" ? "km" : "en",
          theme: saved.theme === "light" ? "light" : "dark",
        };
      },
    },
  ),
);
