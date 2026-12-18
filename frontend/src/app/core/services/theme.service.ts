import { Injectable, computed, effect, signal } from "@angular/core";
import { ThemePreference } from "../models/trainer_models";

const COLOR_SCHEME_STORAGE_KEY = "color-scheme";

@Injectable({ providedIn: "root" })
export class ThemeService {
  readonly preference = signal<ThemePreference>(this.readInitialPreference());
  readonly systemPrefersDark = signal<boolean>(this.readSystemDarkPreference());

  readonly resolvedTheme = computed<"dark" | "light">(() => {
    const activePreference = this.preference();
    if (activePreference === "system") {
      return this.systemPrefersDark() ? "dark" : "light";
    }
    return activePreference;
  });

  readonly monacoThemeName = computed<"vs-dark" | "vs">(() =>
    this.resolvedTheme() === "dark" ? "vs-dark" : "vs"
  );

  constructor() {
    if (typeof window !== "undefined") {
      const darkMediaQuery = window.matchMedia("(prefers-color-scheme: dark)");
      const handleSystemChange = (mediaEvent: MediaQueryListEvent): void => {
        this.systemPrefersDark.set(mediaEvent.matches);
      };
      darkMediaQuery.addEventListener("change", handleSystemChange);

      const handleStorageSync = (storageEvent: StorageEvent): void => {
        if (storageEvent.key === COLOR_SCHEME_STORAGE_KEY) {
          this.preference.set(this.readInitialPreference());
        }
      };
      window.addEventListener("storage", handleStorageSync);
    }

    effect(() => {
      const activePreference = this.preference();
      this.applyMetaColorScheme(activePreference);
    });
  }

  setThemePreference(nextPreference: ThemePreference): void {
    this.preference.set(nextPreference);
    try {
      if (nextPreference === "system") {
        localStorage.removeItem(COLOR_SCHEME_STORAGE_KEY);
      } else {
        localStorage.setItem(COLOR_SCHEME_STORAGE_KEY, nextPreference);
      }
    } catch {
      return;
    }
  }

  toggleOppositeTheme(): void {
    const targetScheme: "dark" | "light" =
      this.resolvedTheme() === "dark" ? "light" : "dark";
    const systemScheme: "dark" | "light" = this.systemPrefersDark() ? "dark" : "light";
    if (targetScheme === systemScheme) {
      this.setThemePreference("system");
    } else {
      this.setThemePreference(targetScheme);
    }
  }

  private readInitialPreference(): ThemePreference {
    try {
      const storedValue = localStorage.getItem(COLOR_SCHEME_STORAGE_KEY);
      if (storedValue === "light" || storedValue === "dark") {
        return storedValue;
      }
      if (storedValue === null) {
        return "dark";
      }
      return "system";
    } catch {
      return "dark";
    }
  }

  private readSystemDarkPreference(): boolean {
    if (typeof window === "undefined" || !window.matchMedia) {
      return true;
    }
    return window.matchMedia("(prefers-color-scheme: dark)").matches;
  }

  private applyMetaColorScheme(selectedPreference: ThemePreference): void {
    if (typeof document === "undefined") {
      return;
    }
    const metaElement = document.querySelector('meta[name="color-scheme"]');
    if (metaElement) {
      metaElement.setAttribute(
        "content",
        selectedPreference === "system" ? "light dark" : selectedPreference
      );
    }
  }
}
