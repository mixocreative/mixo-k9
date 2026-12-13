// The Mixo app language rule, one module to copy (mixo-app-style SKILL.md "Language"). Framework-free.
// Detect from the browser's preferred languages in order; any Chinese is Traditional Chinese; English is the
// fallback. Save only when the person picks one in the language menu: a detected language is not a choice, so it is
// detected again on every load and follows the browser if that changes.
// Trap: writing the language to storage from a state subscriber saves the detected one on the first visit, and from
// then on the browser language is never read again. Write it in the menu's change handler, nowhere else.

/** The app's languages. Add one here and to the catalogs together. */
export type Locale = 'en' | 'zh-Hant' | 'ja';
export const LOCALES: readonly Locale[] = ['en', 'zh-Hant', 'ja'];

/** One language tag to the app's locale: any zh* (Simplified browsers too) -> zh-Hant, ja* -> ja, else en. */
export function resolveLocale(language: string): Locale {
  const normalized = language.toLowerCase();
  if (normalized.startsWith('zh')) return 'zh-Hant';
  if (normalized.startsWith('ja')) return 'ja';
  return 'en';
}

/** The first of the browser's preferred languages the app has, else English: a French-first browser listing zh-TW gets zh-Hant. */
export function pickLocale(languages: readonly string[]): Locale {
  const known = languages.find((language) => /^(en|zh|ja)/i.test(language));
  return known ? resolveLocale(known) : 'en';
}

/** Versioned key: `<app>-locale-v1`. Bump the version only if the stored shape changes. */
export const localeKey = (app: string) => `${app}-locale-v1`;

/** The stored pick if valid, else the browser's languages. Storage can throw (private mode, blocked): never fatal. */
export function loadLocale(app: string): Locale {
  let stored: string | null = null;
  try { stored = localStorage.getItem(localeKey(app)); } catch { /* storage blocked: detect */ }
  if (stored && (LOCALES as readonly string[]).includes(stored)) return stored as Locale;
  return pickLocale(navigator.languages?.length ? navigator.languages : [navigator.language]);
}

/** Call from the language menu's change handler only. Also set `document.documentElement.lang` when applying it. */
export function saveLocale(app: string, locale: Locale): void {
  try { localStorage.setItem(localeKey(app), locale); } catch { /* storage blocked: the pick lasts this page only */ }
}
