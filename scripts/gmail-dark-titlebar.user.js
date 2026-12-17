// ==UserScript==
// @name         Gmail dark window bar
// @namespace    https://github.com/codeurdeter/murloc-setup
// @version      1.0
// @description  Makes the window bar of the installed Gmail app dark instead of white
// @match        https://mail.google.com/*
// @run-at       document-start
// @grant        none
// @noframes
// @updateURL    https://raw.githubusercontent.com/codeurdeter/murloc-setup/main/scripts/gmail-dark-titlebar.user.js
// @downloadURL  https://raw.githubusercontent.com/codeurdeter/murloc-setup/main/scripts/gmail-dark-titlebar.user.js
// ==/UserScript==

(function () {
  'use strict';

  const COLOR = '#1f1f1f'; // change this to any color you like

  function apply() {
    if (!document.head) return;
    const metas = document.querySelectorAll('meta[name="theme-color"]');
    if (metas.length === 0) {
      const meta = document.createElement('meta');
      meta.name = 'theme-color';
      meta.content = COLOR;
      document.head.appendChild(meta);
      return;
    }
    for (const meta of metas) {
      if (meta.content !== COLOR) meta.content = COLOR;
      if (meta.hasAttribute('media')) meta.removeAttribute('media');
    }
  }

  // Gmail can set its own color again while loading, so reapply when <head> changes.
  function watchHead() {
    apply();
    new MutationObserver(apply).observe(document.head, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['content', 'media'],
    });
  }

  if (document.head) {
    watchHead();
  } else {
    const waitForHead = new MutationObserver(() => {
      if (!document.head) return;
      waitForHead.disconnect();
      watchHead();
    });
    waitForHead.observe(document, { childList: true, subtree: true });
  }
})();
