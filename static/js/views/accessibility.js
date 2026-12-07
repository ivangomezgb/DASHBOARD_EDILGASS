import {
  announce,
  getAccessibilityPrefs,
  resetAccessibilityPrefs,
  saveAccessibilityPrefs,
  speakText,
  stopSpeaking,
} from "../accessibility.js";
import { apiFetch, escapeHtml, formatCurrency, showToast, statusBadgeClass } from "../api.js";

export async function renderAccessibilityView(container, ctx) {
  const p = getAccessibilityPrefs();

  container.innerHTML = `
    <div class="section-toolbar">
      <div>
        <strong>Centro de Accesibilidad e Inclusión EDILGASS</strong>
        <span class="muted" style="margin-left:8px;font-size:12.5px;">Ajustes visuales/auditivos WCAG 2.1 y programa de atención prioritaria</span>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn btn-secondary btn-sm" id="a11y-speak-summary-btn">Leer resumen en voz alta</button>
        <button type="button" class="btn btn-ghost btn-sm" id="a11y-stop-speak-btn">Detener voz</button>
        <button type="button" class="btn btn-ghost btn-sm" id="a11y-reset-all-btn">Restablecer ajustes</button>
      </div>
    </div>

    <!-- Inclusion KPIs -->
    <div class="kpi-grid" id="a11y-kpis">
      <div class="kpi-card"><span class="muted">Cargando indicadores de inclusión...</span></div>
    </div>

    <!-- Personal Accessibility Preferences -->
    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">Preferencias Personales de Accesibilidad</h3>
          <p class="card-subtitle">Se aplican en tiempo real y se guardan en tu cuenta EDILGASS</p>
        </div>
        <span class="badge badge-info">Escala actual: <strong id="a11y-scale-label">${p.font_scale}%</strong></span>
      </div>

      <div class="grid-2-col">
        <div style="display:flex;flex-direction:column;gap:10px;">
          <div class="a11y-switch-row">
            <div>
              <strong>Tamaño de tipografía</strong>
              <span>Ajusta el tamaño entre 90% y 140%</span>
            </div>
            <div style="display:flex;gap:6px;align-items:center;">
              <button type="button" class="btn btn-secondary btn-sm" id="a11y-font-dec" aria-label="Reducir tamaño de fuente">A-</button>
              <select id="a11y-font-select" style="width:92px;">
                ${[90, 100, 115, 130, 140]
                  .map((v) => `<option value="${v}" ${p.font_scale === v ? "selected" : ""}>${v}%</option>`)
                  .join("")}
              </select>
              <button type="button" class="btn btn-secondary btn-sm" id="a11y-font-inc" aria-label="Aumentar tamaño de fuente">A+</button>
            </div>
          </div>

          <div class="a11y-switch-row">
            <div>
              <strong>Alto Contraste (WCAG AAA)</strong>
              <span>Aumenta el contraste de textos, tarjetas y botones</span>
            </div>
            <label class="a11y-switch">
              <input type="checkbox" id="a11y-high-contrast" ${p.high_contrast ? "checked" : ""} />
              <span class="a11y-slider"></span>
            </label>
          </div>

          <div class="a11y-switch-row">
            <div>
              <strong>Tipografía Lectura Fácil / Dislexia</strong>
              <span>Fuente clara con mayor espaciado entre letras y palabras</span>
            </div>
            <label class="a11y-switch">
              <input type="checkbox" id="a11y-dyslexia" ${p.dyslexia_font ? "checked" : ""} />
              <span class="a11y-slider"></span>
            </label>
          </div>

          <div class="a11y-switch-row">
            <div>
              <strong>Reducir Animaciones y Movimiento</strong>
              <span>Desactiva transiciones bruscas para sensibilidad vestibular</span>
            </div>
            <label class="a11y-switch">
              <input type="checkbox" id="a11y-motion" ${p.reduced_motion ? "checked" : ""} />
              <span class="a11y-slider"></span>
            </label>
          </div>
        </div>

        <div style="display:flex;flex-direction:column;gap:10px;">
          <div class="a11y-switch-row">
            <div>
              <strong>Foco Visible Reforzado</strong>
              <span>Contorno de alto contraste al navegar con teclado (Tab)</span>
            </div>
            <label class="a11y-switch">
              <input type="checkbox" id="a11y-focus" ${p.focus_highlight ? "checked" : ""} />
              <span class="a11y-slider"></span>
            </label>
          </div>

          <div class="a11y-switch-row">
            <div>
              <strong>Anuncios para Lector de Pantalla</strong>
              <span>Notifica cambios de vista y estado mediante región ARIA Live</span>
            </div>
            <label class="a11y-switch">
              <input type="checkbox" id="a11y-sr" ${p.screen_reader_announcements ? "checked" : ""} />
              <span class="a11y-slider"></span>
            </label>
          </div>

          <div class="a11y-switch-row">
            <div>
              <strong>Lectura Automática por Voz</strong>
              <span>Lee automáticamente mensajes y cambios de sección en español</span>
            </div>
            <label class="a11y-switch">
              <input type="checkbox" id="a11y-voice" ${p.voice_reading ? "checked" : ""} />
              <span class="a11y-slider"></span>
            </label>
          </div>

          <div class="form-grid-2" style="margin-top:2px;">
            <div class="field" style="margin-bottom:0;">
              <label for="a11y-colorblind">Filtro de Daltonismo</label>
              <select id="a11y-colorblind">
                <option value="none" ${p.color_blind_mode === "none" ? "selected" : ""}>Ninguno (Estándar)</option>
                <option value="protanopia" ${p.color_blind_mode === "protanopia" ? "selected" : ""}>Protanopía</option>
                <option value="deuteranopia" ${p.color_blind_mode === "deuteranopia" ? "selected" : ""}>Deuteranopía</option>
                <option value="tritanopia" ${p.color_blind_mode === "tritanopia" ? "selected" : ""}>Tritanopía</option>
                <option value="grayscale" ${p.color_blind_mode === "grayscale" ? "selected" : ""}>Escala de grises</option>
              </select>
            </div>
            <div class="field" style="margin-bottom:0;">
              <label for="a11y-spacing">Espaciado entre líneas</label>
              <select id="a11y-spacing">
                <option value="normal" ${p.line_spacing === "normal" ? "selected" : ""}>Normal (1.5)</option>
                <option value="comfortable" ${p.line_spacing === "comfortable" ? "selected" : ""}>Cómodo (1.75)</option>
                <option value="wide" ${p.line_spacing === "wide" ? "selected" : ""}>Amplio (2.0)</option>
              </select>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Inclusion Analytics -->
    <div class="grid-2-col">
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Necesidades de Apoyo Registradas</h3>
            <p class="card-subtitle">Distribución de ajustes razonables en clientes EDILGASS</p>
          </div>
        </div>
        <div id="a11y-needs-bars"></div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Pedidos Prioritarios Activos</h3>
            <p class="card-subtitle">Entregas En Ruta o Pendientes que requieren atención inclusiva</p>
          </div>
        </div>
        <div id="a11y-priority-orders" class="mini-list"></div>
      </div>
    </div>

    <!-- Priority Customers Table -->
    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">Clientes con Atención Prioritaria e Inclusiva</h3>
          <p class="card-subtitle">Clientes con entrega asistida o canal de comunicación adaptado</p>
        </div>
        <button type="button" class="btn btn-secondary btn-sm" id="a11y-go-customers">Gestionar en Clientes →</button>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Cliente</th>
              <th>Zona / Dirección</th>
              <th>Necesidad de Apoyo</th>
              <th>Canal Preferido</th>
              <th>Prioridad</th>
              <th>Estado</th>
            </tr>
          </thead>
          <tbody id="a11y-priority-tbody"></tbody>
        </table>
      </div>
    </div>

    <!-- Keyboard Shortcuts & WCAG Checklist -->
    <div class="grid-2-col">
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Atajos de Teclado</h3>
            <p class="card-subtitle">Navegación rápida sin necesidad de ratón</p>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <tbody>
              <tr><td><span class="shortcut-kbd">Alt + A</span></td><td>Abrir panel rápido de accesibilidad</td></tr>
              <tr><td><span class="shortcut-kbd">Alt + 1 .. 6</span></td><td>Cambiar entre Dashboard, Ventas, Clientes, Inventario, Reportes y Accesibilidad</td></tr>
              <tr><td><span class="shortcut-kbd">Tab / Shift+Tab</span></td><td>Desplazarse por botones, filtros y tablas</td></tr>
              <tr><td><span class="shortcut-kbd">Esc</span></td><td>Cerrar ventanas modales, alertas o detalle de venta</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Checklist de Cumplimiento WCAG 2.1</h3>
            <p class="card-subtitle">Controles de accesibilidad integrados en el sistema</p>
          </div>
        </div>
        <div id="a11y-wcag-list" class="mini-list"></div>
      </div>
    </div>
  `;

  const syncSave = async (partial, msg) => {
    const updated = await saveAccessibilityPrefs(partial);
    const lbl = document.getElementById("a11y-scale-label");
    if (lbl) lbl.textContent = `${updated.font_scale}%`;
    if (msg) {
      announce(msg);
      showToast(msg, "success");
    }
  };

  document.getElementById("a11y-font-dec").addEventListener("click", () => {
    const next = Math.max(90, getAccessibilityPrefs().font_scale - 10);
    document.getElementById("a11y-font-select").value = String(next);
    syncSave({ font_scale: next }, `Tamaño de letra ajustado al ${next}%`);
  });
  document.getElementById("a11y-font-inc").addEventListener("click", () => {
    const next = Math.min(140, getAccessibilityPrefs().font_scale + 10);
    document.getElementById("a11y-font-select").value = String(next);
    syncSave({ font_scale: next }, `Tamaño de letra ajustado al ${next}%`);
  });
  document.getElementById("a11y-font-select").addEventListener("change", (e) => {
    const val = Number(e.target.value);
    syncSave({ font_scale: val }, `Tamaño de letra ajustado al ${val}%`);
  });

  document.getElementById("a11y-high-contrast").addEventListener("change", (e) =>
    syncSave({ high_contrast: e.target.checked }, e.target.checked ? "Alto contraste activado" : "Alto contraste desactivado")
  );
  document.getElementById("a11y-dyslexia").addEventListener("change", (e) =>
    syncSave({ dyslexia_font: e.target.checked }, e.target.checked ? "Tipografía de lectura fácil activada" : "Tipografía estándar")
  );
  document.getElementById("a11y-motion").addEventListener("change", (e) =>
    syncSave({ reduced_motion: e.target.checked }, e.target.checked ? "Animaciones reducidas" : "Animaciones normales")
  );
  document.getElementById("a11y-focus").addEventListener("change", (e) =>
    syncSave({ focus_highlight: e.target.checked }, "Foco de teclado actualizado")
  );
  document.getElementById("a11y-sr").addEventListener("change", (e) =>
    syncSave({ screen_reader_announcements: e.target.checked }, "Preferencia de lector de pantalla guardada")
  );
  document.getElementById("a11y-voice").addEventListener("change", (e) =>
    syncSave({ voice_reading: e.target.checked }, e.target.checked ? "Lectura automática por voz activada" : "Lectura automática desactivada")
  );
  document.getElementById("a11y-colorblind").addEventListener("change", (e) =>
    syncSave({ color_blind_mode: e.target.value }, "Filtro visual actualizado")
  );
  document.getElementById("a11y-spacing").addEventListener("change", (e) =>
    syncSave({ line_spacing: e.target.value }, "Espaciado de líneas actualizado")
  );

  document.getElementById("a11y-reset-all-btn").addEventListener("click", async () => {
    await resetAccessibilityPrefs();
    showToast("Ajustes restablecidos", "info");
    renderAccessibilityView(container, ctx);
  });

  document.getElementById("a11y-stop-speak-btn").addEventListener("click", () => stopSpeaking());
  document.getElementById("a11y-go-customers").addEventListener("click", () => ctx.navigate("users"));

  // Load inclusion data
  const data = await apiFetch("/api/accessibility/inclusion/summary");
  const k = data.kpis;

  document.getElementById("a11y-kpis").innerHTML = `
    <div class="kpi-card">
      <span class="kpi-label">Clientes Atención Prioritaria</span>
      <span class="kpi-value" style="color:var(--brand-orange);">${k.priority_customers}</span>
      <span class="muted" style="font-size:12px;">de ${k.total_customers} clientes registrados</span>
    </div>
    <div class="kpi-card">
      <span class="kpi-label">Cobertura Inclusiva</span>
      <span class="kpi-value" style="color:var(--brand-sky);">${k.inclusion_pct}%</span>
      <span class="muted" style="font-size:12px;">Base con ajustes registrados</span>
    </div>
    <div class="kpi-card">
      <span class="kpi-label">Pedidos Prioritarios Activos</span>
      <span class="kpi-value" style="color:var(--success);">${k.active_priority_orders}</span>
      <span class="muted" style="font-size:12px;">En Ruta o Pendientes</span>
    </div>
    <div class="kpi-card">
      <span class="kpi-label">Canales Accesibles</span>
      <span class="kpi-value">${k.accessible_channels_count}</span>
      <span class="muted" style="font-size:12px;">Llamada, WhatsApp, Correo</span>
    </div>
  `;

  document.getElementById("a11y-speak-summary-btn").addEventListener("click", () => {
    speakText(
      `Resumen de accesibilidad e inclusión EDILGASS. Hay ${k.priority_customers} clientes con atención prioritaria, que representan el ${k.inclusion_pct} por ciento de la base, y ${k.active_priority_orders} pedidos prioritarios activos.`
    );
  });

  // Render needs breakdown with custom count format
  const needsEl = document.getElementById("a11y-needs-bars");
  if (!data.needs_breakdown.length) {
    needsEl.innerHTML = `<div class="empty-state">Sin necesidades especiales registradas.</div>`;
  } else {
    const maxNeed = Math.max(...data.needs_breakdown.map((x) => x.count), 1);
    needsEl.innerHTML = `
      <div class="hbar-list">
        ${data.needs_breakdown
          .map(
            (n) => `
          <div class="hbar-item">
            <div class="hbar-head">
              <strong>${escapeHtml(n.need)}</strong>
              <strong>${n.count} cliente(s)</strong>
            </div>
            <div class="hbar-track">
              <div class="hbar-fill" style="width:${Math.max(8, Math.round((n.count / maxNeed) * 100))}%"></div>
            </div>
          </div>
        `
          )
          .join("")}
      </div>
    `;
  }

  // Active priority sales
  const ordersEl = document.getElementById("a11y-priority-orders");
  if (!data.active_priority_sales.length) {
    ordersEl.innerHTML = `<div class="empty-state">No hay pedidos prioritarios pendientes o en ruta en este momento.</div>`;
  } else {
    ordersEl.innerHTML = data.active_priority_sales
      .map(
        (s) => `
      <div class="mini-list-item" style="cursor:pointer;" data-sale-id="${s.id}">
        <div class="mini-list-left">
          <span class="badge ${statusBadgeClass(s.status)}">${escapeHtml(s.status)}</span>
          <div>
            <strong>${escapeHtml(s.invoice_number)} · ${escapeHtml(s.customer_name)}</strong>
            <span>${escapeHtml(s.accessibility_needs)} · ${escapeHtml(s.preferred_contact)}</span>
          </div>
        </div>
        <strong>${formatCurrency(s.total)}</strong>
      </div>
    `
      )
      .join("");
    ordersEl.querySelectorAll("[data-sale-id]").forEach((el) => {
      el.addEventListener("click", () => ctx.openSaleDetail(Number(el.dataset.saleId)));
    });
  }

  // Priority customers table
  const tbody = document.getElementById("a11y-priority-tbody");
  if (!data.priority_customers_list.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-state">No hay clientes prioritarios registrados.</td></tr>`;
  } else {
    tbody.innerHTML = data.priority_customers_list
      .map(
        (c) => `
      <tr>
        <td>
          <strong>${escapeHtml(c.full_name)}</strong>
          <div class="muted" style="font-size:11.5px;">${escapeHtml(c.phone)}</div>
        </td>
        <td>
          <strong>Zona ${escapeHtml(c.zone)}</strong>
          <div class="muted" style="font-size:11.5px;">${escapeHtml(c.address)}</div>
        </td>
        <td><span class="badge badge-info">${escapeHtml(c.accessibility_needs)}</span></td>
        <td>${escapeHtml(c.preferred_contact)}</td>
        <td>${c.priority_delivery ? `<span class="badge badge-orange">Entrega Prioritaria</span>` : `<span class="badge badge-neutral">Estándar</span>`}</td>
        <td><span class="badge ${statusBadgeClass(c.status)}">${escapeHtml(c.status)}</span></td>
      </tr>
    `
      )
      .join("");
  }

  // WCAG checklist
  document.getElementById("a11y-wcag-list").innerHTML = data.wcag_checklist
    .map(
      (item) => `
    <div class="mini-list-item">
      <div class="mini-list-left">
        <span class="badge badge-success">${escapeHtml(item.code)}</span>
        <div>
          <strong>${escapeHtml(item.criterion)}</strong>
          <span>${escapeHtml(item.description)}</span>
        </div>
      </div>
      <span class="badge badge-info">${escapeHtml(item.status)}</span>
    </div>
  `
    )
    .join("");
}
