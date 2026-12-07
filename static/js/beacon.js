/*
 * Human-confirmation beacon (static/js/beacon.js)
 *
 * Sends ONE tiny POST per page load, but only once a real person is probably there:
 * on the first interaction (mouse, touch, key, scroll) or after the tab has been
 * visible for 3 seconds. Plain scrapers never run JavaScript, and most automation
 * tools set navigator.webdriver, so neither shows up in the human numbers.
 * Visitors who leave in under 3 seconds without touching anything are not counted,
 * so the human figure is deliberately conservative.
 */
(function () {
  'use strict';

  if (navigator.webdriver) return;      // Selenium, Puppeteer, Playwright and friends
  if (window.__olnBeacon) return;       // never send twice (e.g. after a layout swap)
  window.__olnBeacon = true;

  var ENDPOINT = '/api/beacon/';
  var DELAY_MS = 3000;
  var EVENTS = ['pointerdown', 'keydown', 'scroll', 'touchstart', 'mousemove'];
  var timer = null;
  var sent = false;

  function cleanup() {
    clearTimeout(timer);
    EVENTS.forEach(function (name) { window.removeEventListener(name, send, true); });
    document.removeEventListener('visibilitychange', arm);
  }

  function send() {
    if (sent) return;
    sent = true;
    cleanup();

    var body = JSON.stringify({ p: location.pathname });
    try {
      if (navigator.sendBeacon &&
          navigator.sendBeacon(ENDPOINT, new Blob([body], { type: 'application/json' }))) {
        return;
      }
    } catch (e) { /* fall through to fetch */ }

    try {
      fetch(ENDPOINT, {
        method: 'POST',
        body: body,
        headers: { 'Content-Type': 'application/json' },
        keepalive: true
      }).catch(function () {});
    } catch (e) { /* analytics must never break the page */ }
  }

  // (Re)start the countdown whenever the tab becomes visible; pause it while hidden.
  function arm() {
    clearTimeout(timer);
    if (document.visibilityState === 'visible') timer = setTimeout(send, DELAY_MS);
  }

  EVENTS.forEach(function (name) {
    window.addEventListener(name, send, { once: true, passive: true, capture: true });
  });
  document.addEventListener('visibilitychange', arm);
  arm();
})();