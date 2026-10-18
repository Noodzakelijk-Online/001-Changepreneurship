import assert from 'node:assert/strict';
import test from 'node:test';
import { landingCopy } from './landingCopy.js';

test('landing page provides matching English and Dutch copy for every visible content group', () => {
  assert.deepEqual(Object.keys(landingCopy.en), Object.keys(landingCopy.nl));
  for (const key of Object.keys(landingCopy.en)) {
    const english = landingCopy.en[key];
    const dutch = landingCopy.nl[key];
    if (Array.isArray(english)) {
      assert.equal(dutch.length, english.length, `${key} should have the same number of translations`);
      assert.ok(english.every(Boolean), `${key} has empty English copy`);
      assert.ok(dutch.every(Boolean), `${key} has empty Dutch copy`);
    } else {
      assert.ok(english, `${key} has empty English copy`);
      assert.ok(dutch, `${key} has empty Dutch copy`);
      if (key === 'brandSubtitle') {
        assert.equal(english, 'Venture-building simplified');
        assert.equal(dutch, 'Venture-building simplified');
      } else {
        assert.notEqual(english, dutch, `${key} should be translated in both locales`);
      }
    }
  }
  assert.deepEqual(landingCopy.en.signalLabels, ['Your venture', 'Your next step', 'Your progress', 'Support when needed']);
  assert.deepEqual(landingCopy.nl.signalLabels, ['Jouw venture', 'Jouw volgende stap', 'Jouw voortgang', 'Hulp wanneer nodig']);
});
