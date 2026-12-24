/**
 * White-label switch for the visible product name and logo. Text and logo only: the business, the legal pages, the
 * API, emails and receipts stay FoodSavo.
 *
 * This repository is the FoodFlow AI edition, so FoodFlow AI is the default. Set REACT_APP_BRAND=foodsavo to show
 * the FoodSavo name instead. The FoodFlow AI logo and icons are the files in public/.
 *
 * In a branded build every "FoodSavo" in the page text, the tab title and alt/placeholder/aria-label/title attributes is
 * replaced as soon as it is drawn (before the browser paints, so there is no flash). Anything inside an element with the
 * `data-brand-keep` attribute is left alone: the Terms, Privacy, Refund and Cookies pages use it, because they name the
 * legal business. The logo image is swapped at build time by copying brands/<name>/ over the build folder.
 */
import React from 'react';

const BRANDS = {
  foodsavo: { key: 'foodsavo', name: 'FoodSavo', parent: null },
  foodflow: { key: 'foodflow', name: 'FoodFlow AI', parent: 'FoodSavo' },
};

export const BRAND = BRANDS[String(process.env.REACT_APP_BRAND || 'foodflow').toLowerCase()] || BRANDS.foodflow;
export const isBranded = BRAND.key !== 'foodsavo';

const FROM = /FoodSavo/g;
const ATTRS = ['alt', 'title', 'placeholder', 'aria-label'];
const SKIP_TAGS = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEXTAREA']);

const swap = (s) => (typeof s === 'string' && s.includes('FoodSavo') ? s.replace(FROM, BRAND.name) : s);
const kept = (el) => !!(el && el.closest && el.closest('[data-brand-keep]'));

function swapText(node) {
  const parent = node.parentElement;
  if (!parent || SKIP_TAGS.has(parent.tagName) || kept(parent)) return;
  if (node.nodeValue && node.nodeValue.includes('FoodSavo')) node.nodeValue = swap(node.nodeValue);
}

function swapElement(el) {
  if (el.nodeType !== 1 || SKIP_TAGS.has(el.tagName) || kept(el)) return;
  for (const a of ATTRS) {
    const v = el.getAttribute(a);
    if (v && v.includes('FoodSavo')) el.setAttribute(a, swap(v));
  }
}

function walk(root) {
  if (root.nodeType === 3) { swapText(root); return; }
  if (root.nodeType !== 1 || SKIP_TAGS.has(root.tagName) || kept(root)) return;
  swapElement(root);
  const tw = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  let n = tw.nextNode();
  while (n) {
    if (n.nodeType === 3) swapText(n);
    else if (SKIP_TAGS.has(n.tagName)) { n = tw.nextSibling() || tw.nextNode(); continue; }
    else swapElement(n);
    n = tw.nextNode();
  }
}

/** Call once at start-up. Does nothing in the normal FoodSavo build. */
export function installBrand() {
  if (!isBranded || typeof document === 'undefined') return;
  const fixTitle = () => { if (document.title.includes('FoodSavo')) document.title = swap(document.title); };
  const run = () => { walk(document.body); fixTitle(); };
  const observer = new MutationObserver((records) => {
    for (const r of records) {
      if (r.type === 'childList') r.addedNodes.forEach((n) => walk(n));
      else if (r.type === 'characterData') swapText(r.target);
      else if (r.type === 'attributes') swapElement(r.target);
    }
    fixTitle();
  });
  const start = () => {
    run();
    observer.observe(document.documentElement, { childList: true, subtree: true, characterData: true,
      attributes: true, attributeFilter: ATTRS });
  };
  if (document.body) start(); else document.addEventListener('DOMContentLoaded', start);
}

/** Wrap text that must keep the business name (legal pages). */
export function KeepBusinessName({ children }) {
  return <div data-brand-keep="true">{children}</div>;
}
