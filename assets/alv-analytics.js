/* American Legal Voice: optional Google Analytics, no advertising. */
(function () {
  'use strict';
  var id = 'G-M3PP5JBHVC', key = 'alv-analytics-consent-v1', started = false;
  var disable = 'ga-disable-' + id;
  var blocked = navigator.globalPrivacyControl === true;
  var choice = '';
  try { choice = localStorage.getItem(key) || ''; } catch (_) {}
  window[disable] = true;

  function start() {
    if (started || blocked || choice !== 'allow' || location.search) return;
    started = true;
    window[disable] = false;
    window.dataLayer = window.dataLayer || [];
    function gtag() { window.dataLayer.push(arguments); }
    window.gtag = gtag;
    gtag('consent', 'default', {analytics_storage:'denied', ad_storage:'denied', ad_user_data:'denied', ad_personalization:'denied'});
    gtag('consent', 'update', {analytics_storage:'granted', ad_storage:'denied', ad_user_data:'denied', ad_personalization:'denied'});
    var page = location.origin + location.pathname;
    var canonical = document.querySelector('link[rel="canonical"]');
    if (canonical) {
      try { var u = new URL(canonical.href); if (u.origin === location.origin) page = u.origin + u.pathname; } catch (_) {}
    }
    var ref = '';
    try { if (document.referrer) ref = new URL(document.referrer).origin + '/'; } catch (_) {}
    gtag('js', new Date());
    gtag('config', id, {send_page_view:false, allow_google_signals:false, allow_ad_personalization_signals:false, page_location:page, page_referrer:ref});
    gtag('event','page_view',{page_location:page,page_referrer:ref,page_title:document.title});
    var tag = document.createElement('script');
    tag.async = true;
    tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + id;
    tag.referrerPolicy = 'no-referrer';
    document.head.appendChild(tag);
  }

  function clearAnalyticsCookies() {
    document.cookie.split(';').forEach(function (entry) {
      var name = entry.split('=')[0].trim();
      if (!/^_ga(?:_|$)/.test(name)) return;
      ['', location.hostname, '.americanlegalvoice.com'].forEach(function (domain) {
        document.cookie = name + '=; Max-Age=0; Path=/; SameSite=Lax' + (domain ? '; Domain=' + domain : '');
      });
    });
  }
  function choose(value) {
    choice = value;
    try { localStorage.setItem(key, value); } catch (_) {}
    panel.hidden = true;
    if (value === 'allow') { start(); return; }
    window[disable] = true;
    clearAnalyticsCookies();
    if (started) location.reload();
  }

  var style = document.createElement('style');
  style.textContent = '#alv-analytics-panel{position:fixed;z-index:10000;left:16px;bottom:76px;width:min(420px,calc(100vw - 32px));max-height:calc(100vh - 100px);overflow:auto;box-sizing:border-box;background:#fff;color:#17283d;border:1px solid #d8dfe7;border-radius:10px;padding:16px;box-shadow:0 5px 28px #10264030;font:14px/1.5 system-ui,sans-serif;text-align:left}#alv-analytics-panel[hidden]{display:none!important}#alv-analytics-panel p{margin:8px 0 12px;color:#17283d}#alv-analytics-panel a{color:#174b81;text-decoration:underline}#alv-analytics-panel button{font:600 14px system-ui,sans-serif;cursor:pointer;min-height:40px;padding:8px 12px;border:1px solid #174b81;border-radius:6px;color:#fff;background:#174b81}#alv-analytics-panel .alv-analytics-choices{display:flex;flex-wrap:wrap;gap:8px}#alv-analytics-settings{font:inherit;cursor:pointer;background:none;border:0;padding:4px 0;color:inherit;text-decoration:underline}';
  document.head.appendChild(style);
  var panel = document.createElement('aside');
  panel.id = 'alv-analytics-panel';
  panel.setAttribute('aria-label','Optional analytics settings');
  panel.innerHTML = '<strong>Website analytics</strong><p>With your permission, Google Analytics uses cookies to measure visits and improve this website. Advertising tracking is disabled. Rejecting does not affect access. <a href="/privacy-policy.html">Privacy policy</a>.</p><div class="alv-analytics-choices"><button type="button" data-choice="allow">Allow analytics</button><button type="button" data-choice="deny">Reject analytics</button></div>';
  panel.hidden = true;
  document.body.appendChild(panel);
  panel.querySelector('[data-choice="allow"]').addEventListener('click', function () { choose('allow'); });
  panel.querySelector('[data-choice="deny"]').addEventListener('click', function () { choose('deny'); });
  if (blocked) {
    panel.querySelector('[data-choice="allow"]').disabled = true;
    panel.querySelector('p').textContent = 'Analytics is disabled because your browser signals Global Privacy Control. You can use the website normally.';
    clearAnalyticsCookies();
  }
  var settings = document.createElement('button');
  settings.type = 'button';
  settings.id = 'alv-analytics-settings';
  settings.textContent = 'Analytics privacy settings';
  settings.addEventListener('click', function () { panel.hidden = !panel.hidden; if (!panel.hidden) panel.querySelector('[data-choice="deny"]').focus(); });
  (document.querySelector('footer') || document.body).appendChild(settings);
  if (!choice && !blocked) panel.hidden = false;
  if (choice === 'allow' && !blocked) start();
})();
