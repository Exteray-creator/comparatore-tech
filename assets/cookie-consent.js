(function () {
  "use strict";

  var storageKey = "setupsmart_cookie_preferences_v1";
  var root = document.getElementById("cookie-consent-root");

  function readPreferences() {
    try {
      var value = JSON.parse(window.localStorage.getItem(storageKey) || "null");
      if (!value || typeof value !== "object" || Array.isArray(value) || value.necessary !== true ||
          typeof value.analytics !== "boolean" || typeof value.advertising !== "boolean") return null;
      return {
        necessary: true,
        analytics: value.analytics === true,
        advertising: value.advertising === true
      };
    } catch (error) {
      console.warn("Impossibile leggere le preferenze privacy salvate.", error);
      return null;
    }
  }

  function showStorageError() {
    var status = document.getElementById("cookie-save-status");
    var bannerStatus = root && root.querySelector("[data-consent-error]");
    var message = "Impossibile salvare la scelta in questo browser. Controlla le impostazioni di archiviazione e riprova.";
    if (status) status.textContent = message;
    if (bannerStatus) bannerStatus.textContent = message;
  }

  function savePreferences(preferences) {
    var value = {
      necessary: true,
      analytics: preferences.analytics === true,
      advertising: preferences.advertising === true,
      updated_at: new Date().toISOString()
    };
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(value));
    } catch (error) {
      console.warn("Impossibile salvare le preferenze privacy.", error);
      showStorageError();
      return null;
    }
    if (root) root.innerHTML = "";
    window.dispatchEvent(new CustomEvent("setupsmart:consent-change", { detail: value }));
    return value;
  }

  function showBanner() {
    if (!root || readPreferences()) return;
    root.innerHTML = '<section class="cookie-consent" role="dialog" aria-modal="false" aria-labelledby="cookie-title">' +
      '<div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div class="max-w-xl">' +
      '<h2 id="cookie-title" class="text-sm font-bold text-white">Le tue preferenze</h2>' +
      '<p class="mt-1 text-xs leading-5 text-slate-400">Usiamo solo la memoria locale necessaria a ricordare le preferenze. Analisi e annunci non sono attivi; puoi scegliere se autorizzarli per funzionalità future. <a href="cookie.html">Dettagli e impostazioni</a>.</p></div>' +
      '<div class="flex shrink-0 flex-wrap gap-2"><button type="button" data-consent="necessary" class="rounded-lg border border-white/15 px-3 py-2 text-[11px] font-semibold text-slate-200 hover:bg-white/5">Solo necessari</button>' +
      '<button type="button" data-consent="all" class="rounded-lg bg-cyan-300 px-3 py-2 text-[11px] font-bold text-slate-950 hover:bg-cyan-200">Accetta opzionali</button></div></div></section>';
    root.querySelector("section").insertAdjacentHTML("beforeend", '<p data-consent-error class="mt-2 text-xs text-rose-300" role="status" aria-live="polite"></p>');
    root.querySelector('[data-consent="necessary"]').addEventListener("click", function () {
      savePreferences({ analytics: false, advertising: false });
    });
    root.querySelector('[data-consent="all"]').addEventListener("click", function () {
      savePreferences({ analytics: true, advertising: true });
    });
  }

  window.SetupSmartConsent = {
    get: readPreferences,
    save: savePreferences,
    showBanner: showBanner
  };
  showBanner();
}());
