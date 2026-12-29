import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { copy, keys, tr } from './guideCopy.js';
import { languages } from './languages.js';

const src = name => readFileSync(new URL(name, import.meta.url), 'utf8');

test('every supported language has native copy for all guided actions', () => {
  assert.equal(languages.length, 11);
  for (const [code] of languages) {
    assert.ok(copy[code], 'missing language ' + code);
    for (const key of keys) {
      const value = copy[code][key];
      assert.ok(typeof value === 'string' && value.trim().length > 0, code + ' missing ' + key);
    }
  }
  assert.equal(Object.keys(copy).length, 11);
  assert.notEqual(tr('te-IN', 'save'), tr('hi-IN', 'save'));
  assert.notEqual(tr('te-IN', 'save'), tr('en-IN', 'save'));
});

test('welcome and guide expose the language selector with an accessible label', () => {
  const guide = src('./Guide.jsx');
  assert.match(guide, /aria-label="Language"/);
  assert.match(guide, /aria-label="Exit"/);
  assert.match(guide, /aria-pressed=\{lang===code\}/);
  assert.match(guide, /aria-label=\{'Step '/);
  assert.match(guide, /tabIndex=\{-1\} ref=\{heading\}/);
  assert.match(guide, /heading\.current\?\.focus\(\)/);
  assert.match(guide, /prefers-reduced-motion|role="status"|aria-live/);
});

test('keyboard focus outlines, viewport and reduced motion are defined', () => {
  const style = src('./style.css');
  const guideStyle = src('./guide.css');
  const html = src('../index.html');
  assert.match(style, /:focus-visible\{outline:3px/);
  assert.match(guideStyle, /:focus-visible\{outline:3px/);
  assert.match(guideStyle, /prefers-reduced-motion:reduce/);
  assert.match(html, /name="viewport"/);
});

test('document language follows the selected language and charts have accessible roles', () => {
  const main = src('./main.jsx');
  assert.match(main, /document\.documentElement\.lang = language/);
  assert.match(main, /role="img" aria-label="Seven day cash movement bar chart"/);
  assert.match(main, /role="img" aria-label="Seven day income versus expenses chart"/);
  assert.match(main, /aria-label="Search transactions"/);
  assert.match(main, /aria-label="Party name"/);
});

test('screen readers get live status for async work and actionable labels', () => {
  const capture = src('./Capture.jsx');
  const insights = src('./Insights.jsx');
  assert.match(capture, /aria-live="polite"/);
  assert.match(capture, /role="status"/);
  assert.match(capture, /role="alert"/);
  assert.match(insights, /aria-label="Ask a question about your ledger"/);
  assert.match(insights, /aria-label="Savings goal title"/);
  assert.match(insights, /aria-label="Savings goal target in rupees"/);
});
