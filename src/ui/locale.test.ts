import { expect, test } from 'vitest';
import { localeKey, pickLocale, STORAGE_APP, t } from './locale';

test('t gives the English string, and falls back to it in a language whose catalog lacks the key', () => {
  expect(t('title.pose.rotate')).toBe('Rotate joints');
  expect(t('title.pose.rotate', 'ja')).toBe('Rotate joints');
});

test('the skill\'s language rule is reachable through locale.ts', () => {
  expect(pickLocale(['fr-FR', 'zh-TW'])).toBe('zh-Hant');
  expect(localeKey(STORAGE_APP)).toBe('mixok9-locale-v1');
});
