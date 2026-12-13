import { expect, test } from 'vitest';
import { itemName, localeKey, pickLocale, STORAGE_APP, t, tOr } from './locale';

test('t gives the English string, and falls back to it in a language whose catalog lacks the key', () => {
  expect(t('title.pose.rotate')).toBe('Rotate joints');
  expect(t('title.boot', 'ja')).toBe('Starting');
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

test('every word of posing by hand is there in Traditional Chinese and Japanese', () => {
  const keys = ['title.pose.rotate', 'title.pose.drag', 'pose.edited', 'pose.tips', 'pose.saveMine', 'pose.myPoses', 'pose.removeMine', 'pose.pickJoint', 'pose.twist', 'pose.atStop', 'pose.lock', 'pose.missed', 'pose.resetJoint', 'pose.resetAll', 'pose.mirrorLeft', 'pose.mirrorRight', 'pose.left', 'pose.right', 'pose.rotateHintMouse', 'pose.rotateHintTouch', 'pose.dragHintMouse', 'pose.dragHintTouch', 'warn.WARN-TIPS'] as const;
  for (const key of keys) for (const locale of ['zh-Hant', 'ja'] as const) expect(t(key, locale), `${locale} ${key}`).not.toBe(t(key));
  // A joint is named by its bone id without side and number; every joint the rig can turn has a word.
  const bases = ['pelvis', 'spine', 'neck', 'head', 'jaw', 'ear', 'scapula', 'upper_arm', 'forearm', 'front_pastern', 'front_paw', 'thigh', 'shin', 'hind_pastern', 'hind_paw', 'tail', 'front', 'hind'];
  for (const base of bases) for (const locale of ['en', 'zh-Hant', 'ja'] as const) expect(tOr(`joint.${base}`, '', locale), `${locale} ${base}`).not.toBe('');
});
