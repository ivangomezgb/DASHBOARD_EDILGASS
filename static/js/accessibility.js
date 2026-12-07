import { apiFetch, getToken, showToast } from "./api.js";

const A11Y_STORAGE_KEY = "edilgass_a11y_prefs";

export const DEFAULT_A11Y_PREFS = {
  font_scale: 100,
  high_contrast: false,
  dyslexia_font: false,
  reduced_motion: false,
  color_blind_mode: "none",
  focus_highlight: true,
  line_spacing: "normal",
  screen_reader_announcements: true,
  voice_reading: false,
};

let currentPrefs = { ...DEFAULT_A11Y_PREFS };

export function getAccessibilityPrefs() {
  return { ...currentPrefs };
}

export function loadLocalAccessibilityPrefs() {
  try {
    const raw = localStorage.getItem(A11Y_STORAGE_KEY);
    if (raw) {
      currentPrefs = { ...DEFAULT_A11Y_PREFS, ...JSON.parse(raw) };
    }
  } catch {
    currentPrefs = { ...DEFAULT_A11Y_PREFS };
  }
  applyAccessibilityPrefs(currentPrefs);
  return getAccessibilityPrefs();
}

export function applyAccessibilityPrefs(prefs) {
  const merged = { ...DEFAULT_A11Y_PREFS, ...prefs };
  currentPrefs = merged;
  const root = document.documentElement;
  root.style.setProperty("--font-scale", String(Number(merged.font_scale || 100) / 100));
  root.setAttribute("data-high-contrast", merged.high_contrast ? "true" : "false");
  root.setAttribute("data-dyslexia-font", merged.dyslexia_font ? "true" : "false");
  root.setAttribute("data-reduced-motion", merged.reduced_motion ? "true" : "false");
  root.setAttribute("data-colorblind", merged.color_blind_mode || "none");
  root.setAttribute("data-focus-highlight", merged.focus_highlight ? "true" : "false");
  root.setAttribute("data-line-spacing", merged.line_spacing || "normal");
  localStorage.setItem(A11Y_STORAGE_KEY, JSON.stringify(merged));
}

export async function syncAccessibilityFromServer() {
  if (!getToken()) return getAccessibilityPrefs();
  try {
    const res = await apiFetch("/api/accessibility/preferences");
    if (res && res.preferences) {
      applyAccessibilityPrefs(res.preferences);
    }
  } catch {
    // Keep local prefs if offline or unauthenticated
  }
  return getAccessibilityPrefs();
}

export async function saveAccessibilityPrefs(partialPrefs) {
  const next = { ...currentPrefs, ...partialPrefs };
  applyAccessibilityPrefs(next);
  if (getToken()) {
    try {
      const res = await apiFetch("/api/accessibility/preferences", {
        method: "PUT",
        body: JSON.stringify(next),
      });
      if (res && res.preferences) {
        applyAccessibilityPrefs(res.preferences);
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }
  return getAccessibilityPrefs();
}

export async function resetAccessibilityPrefs() {
  applyAccessibilityPrefs(DEFAULT_A11Y_PREFS);
  if (getToken()) {
    try {
      const res = await apiFetch("/api/accessibility/preferences/reset", {
        method: "POST",
      });
      if (res && res.preferences) {
        applyAccessibilityPrefs(res.preferences);
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }
  announce("Preferencias de accesibilidad restablecidas a los valores predeterminados.");
  return getAccessibilityPrefs();
}

export function announce(message, { forceVoice = false } = {}) {
  if (!message) return;
  if (currentPrefs.screen_reader_announcements) {
    const region = document.getElementById("sr-announcer");
    if (region) {
      region.textContent = "";
      requestAnimationFrame(() => {
        region.textContent = message;
      });
    }
  }
  if (forceVoice || currentPrefs.voice_reading) {
    speakText(message, { quietUnavailable: !forceVoice });
  }
}

export function speakText(text, { quietUnavailable = false } = {}) {
  if (!("speechSynthesis" in window)) {
    if (!quietUnavailable) {
      showToast("Tu navegador no soporta lectura por voz (SpeechSynthesis).", "warning");
    }
    return false;
  }
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "es-CO";
    utter.rate = 0.98;
    window.speechSynthesis.speak(utter);
    return true;
  } catch {
    return false;
  }
}

export function stopSpeaking() {
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
}

export function openQuickAccessibilityModal(openModal, closeModal, onChanged) {
  const p = getAccessibilityPrefs();
  const html = `
    <div style="display:flex;flex-direction:column;gap:12px;">
      <div class="a11y-switch-row">
        <div>
          <strong>Tamaño de texto (${p.font_scale}%)</strong>
          <span>Escala global de 90% a 140%</span>
        </div>
        <div style="display:flex;gap:6px;align-items:center;">
          <button type="button" class="btn btn-secondary btn-sm" id="qa-font-dec" aria-label="Reducir texto">A-</button>
          <button type="button" class="btn btn-secondary btn-sm" id="qa-font-reset">100%</button>
          <button type="button" class="btn btn-secondary btn-sm" id="qa-font-inc" aria-label="Aumentar texto">A+</button>
        </div>
      </div>

      <div class="a11y-switch-row">
        <div>
          <strong>Alto contraste (WCAG AAA)</strong>
          <span>Colores de máximo contraste y bordes visibles</span>
        </div>
        <label class="a11y-switch">
          <input type="checkbox" id="qa-high-contrast" ${p.high_contrast ? "checked" : ""} />
          <span class="a11y-slider"></span>
        </label>
      </div>

      <div class="a11y-switch-row">
        <div>
          <strong>Tipografía lectura fácil / dislexia</strong>
          <span>Mayor espaciado entre letras y palabras</span>
        </div>
        <label class="a11y-switch">
          <input type="checkbox" id="qa-dyslexia" ${p.dyslexia_font ? "checked" : ""} />
          <span class="a11y-slider"></span>
        </label>
      </div>

      <div class="a11y-switch-row">
        <div>
          <strong>Reducir animaciones</strong>
          <span>Evita transiciones y movimientos rápidos</span>
        </div>
        <label class="a11y-switch">
          <input type="checkbox" id="qa-motion" ${p.reduced_motion ? "checked" : ""} />
          <span class="a11y-slider"></span>
        </label>
      </div>

      <div class="a11y-switch-row">
        <div>
          <strong>Foco visible reforzado</strong>
          <span>Resalta el elemento activo al navegar con Tab</span>
        </div>
        <label class="a11y-switch">
          <input type="checkbox" id="qa-focus" ${p.focus_highlight ? "checked" : ""} />
          <span class="a11y-slider"></span>
        </label>
      </div>

      <div class="field" style="margin-bottom:0;">
        <label for="qa-colorblind">Filtro para daltonismo</label>
        <select id="qa-colorblind">
          <option value="none" ${p.color_blind_mode === "none" ? "selected" : ""}>Sin filtro (Estándar)</option>
          <option value="protanopia" ${p.color_blind_mode === "protanopia" ? "selected" : ""}>Protanopía (Rojo-Verde)</option>
          <option value="deuteranopia" ${p.color_blind_mode === "deuteranopia" ? "selected" : ""}>Deuteranopía (Verde)</option>
          <option value="tritanopia" ${p.color_blind_mode === "tritanopia" ? "selected" : ""}>Tritanopía (Azul-Amarillo)</option>
          <option value="grayscale" ${p.color_blind_mode === "grayscale" ? "selected" : ""}>Escala de grises</option>
        </select>
      </div>

      <div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:space-between;margin-top:6px;">
        <div style="display:flex;gap:8px;">
          <button type="button" class="btn btn-secondary btn-sm" id="qa-speak-btn">Leer pantalla</button>
          <button type="button" class="btn btn-ghost btn-sm" id="qa-reset-btn">Restablecer</button>
        </div>
        <button type="button" class="btn btn-primary btn-sm" id="qa-close-btn">Listo</button>
      </div>
    </div>
  `;

  openModal("Accesibilidad Rápida (Alt + A)", html);

  const updateAndRerender = async (partial) => {
    await saveAccessibilityPrefs(partial);
    if (onChanged) onChanged();
  };

  document.getElementById("qa-font-dec")?.addEventListener("click", async () => {
    const next = Math.max(90, getAccessibilityPrefs().font_scale - 10);
    await updateAndRerender({ font_scale: next });
    openQuickAccessibilityModal(openModal, closeModal, onChanged);
  });
  document.getElementById("qa-font-reset")?.addEventListener("click", async () => {
    await updateAndRerender({ font_scale: 100 });
    openQuickAccessibilityModal(openModal, closeModal, onChanged);
  });
  document.getElementById("qa-font-inc")?.addEventListener("click", async () => {
    const next = Math.min(140, getAccessibilityPrefs().font_scale + 10);
    await updateAndRerender({ font_scale: next });
    openQuickAccessibilityModal(openModal, closeModal, onChanged);
  });

  document.getElementById("qa-high-contrast")?.addEventListener("change", (e) =>
    updateAndRerender({ high_contrast: e.target.checked })
  );
  document.getElementById("qa-dyslexia")?.addEventListener("change", (e) =>
    updateAndRerender({ dyslexia_font: e.target.checked })
  );
  document.getElementById("qa-motion")?.addEventListener("change", (e) =>
    updateAndRerender({ reduced_motion: e.target.checked })
  );
  document.getElementById("qa-focus")?.addEventListener("change", (e) =>
    updateAndRerender({ focus_highlight: e.target.checked })
  );
  document.getElementById("qa-colorblind")?.addEventListener("change", (e) =>
    updateAndRerender({ color_blind_mode: e.target.value })
  );

  document.getElementById("qa-speak-btn")?.addEventListener("click", () => {
    const title = document.getElementById("topbar-title")?.textContent || "Panel EDILGASS";
    const mainText = document.getElementById("view-container")?.innerText?.slice(0, 400) || "";
    speakText(`${title}. ${mainText}`);
  });

  document.getElementById("qa-reset-btn")?.addEventListener("click", async () => {
    await resetAccessibilityPrefs();
    if (onChanged) onChanged();
    openQuickAccessibilityModal(openModal, closeModal, onChanged);
  });

  document.getElementById("qa-close-btn")?.addEventListener("click", closeModal);
}
