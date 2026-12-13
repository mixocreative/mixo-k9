import { expect, test } from 'vitest';
import { itemName, localeKey, pickLocale, STORAGE_APP, t, tOr } from './locale';

test('t gives the English string, and falls back to it in a language whose catalog lacks the key', () => {
  expect(t('title.pose.rotate')).toBe('Rotate joints');
  expect(t('title.pose.rotate', 'ja')).toBe('Rotate joints');
});

test('the skill\'s language rule is reachable through locale.ts', () => {
  expect(pickLocale(['fr-FR', 'zh-TW'])).toBe('zh-Hant');
  expect(localeKey(STORAGE_APP)).toBe('mixok9-locale-v1');
});

test('the part rows have their words in Traditional Chinese and Japanese, and an item its own name', () => {
  expect(t('fit.ears', 'zh-Hant')).toBe('耳朵');
  expect(t('fit.breedsOwn', 'ja')).toBe('犬種のまま');
  expect(itemName({ en: 'Erect ears', ja: '立ち耳' }, 'ja')).toBe('立ち耳');
  expect(itemName({ en: 'Erect ears' }, 'zh-Hant')).toBe('Erect ears');
});

test('every fit slider the Labrador has is has its own words in Traditional Chinese and Japanese', () => {
  const ids = ['build', 'body-length', 'leg-length', 'muzzle-length', 'head-size', 'skull-width', 'muzzle-depth', 'ear-set', 'neck-length', 'neck-thickness', 'chest-depth', 'chest-width', 'belly-tuck', 'topline', 'tail-set'];
  // A missing string falls back to English, so a translated one must differ from it.
  for (const id of ids) for (const locale of ['zh-Hant', 'ja'] as const) expect(tOr(`fitControl.fit.${id}`, '', locale), `${locale} ${id}`).not.toBe(tOr(`fitControl.fit.${id}`, '', 'en'));
});
