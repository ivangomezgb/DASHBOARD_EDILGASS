import { apiFetch, clearSession, escapeHtml, getStoredUser, getToken, initials, setSession, showToast } from "./api.js";
import {
  announce,
  loadLocalAccessibilityPrefs,
  openQuickAccessibilityModal,
  syncAccessibilityFromServer,
} from "./accessibility.js";
import { initAuth, logoutUser, openProfileModal } from "./auth.js";
import { renderDashboardView, repaintDashboardCharts } from "./views/dashboard.js";
import { openNewSaleModal, openSaleDetailDrawer, renderSalesView, setSalesSearch } from "./views/sales.js";
import { renderUsersView } from "./views/users.js";
import { renderInventoryView } from "./views/inventory.js";
import { renderReportsView } from "./views/reports.js";
import { renderAccessibilityView } from "./views/accessibility.js";

const VIEW_META = {
  dashboard: { title: "Dashboard General", subtitle: "Resumen operativo, ventas e indicadores de EDILGASS" },
  sales: { title: "Ventas y Detalle de Facturas", subtitle: "Gestión de pedidos, estados de despacho y comprobantes" },
  users: { title: "Clientes, Usuarios Nuevos y Equipo", subtitle: "Control de altas recientes y permisos del personal" },
  inventory: { title: "Inventario y Catálogo GLP", subtitle: "Stock en planta, precios unitarios y alertas de reposición" },
  reports: { title: "Reportes y Exportación CSV", subtitle: "Rendimiento por vendedor, zonas geográficas y descargas" },
  accessibility: {
    title: "Accesibilidad e Inclusión",
    subtitle: "Preferencias WCAG 2.1, lectura asistida y programa de atención prioritaria",
  },
};

let currentUser = null;
let currentView = "dashboard";

const ctx = {
  getUser: () => currentUser,
  navigate: (viewName) => navigateTo(viewName),
  refreshCurrentView: () => navigateTo(currentView),
  openSaleDetail: (saleId) => openSaleDetailDrawer(saleId, ctx),
  openModal,
  closeModal,
  updateAlerts,
};

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("edilgass_theme", theme);
  const sunIcon = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>`;
  const moonIcon = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`;
  document.querySelectorAll(".theme-icon-slot").forEach((slot) => {
    slot.innerHTML = theme === "dark" ? sunIcon : moonIcon;
  });
  if (currentView === "dashboard") {
    requestAnimationFrame(() => repaintDashboardCharts());
  }
}

function toggleTheme() {
  const active = document.documentElement.getAttribute("data-theme") || "dark";
  applyTheme(active === "dark" ? "light" : "dark");
}

function openModal(title, bodyHtml) {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = bodyHtml;
  document.getElementById("modal-overlay").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-overlay").classList.add("hidden");
  document.getElementById("modal-body").innerHTML = "";
}

function closeDrawer() {
  document.getElementById("drawer-overlay").classList.add("hidden");
}

function syncUserUI(user) {
  currentUser = user;
  if (!user) return;
  const init = initials(user.full_name);
  document.getElementById("sidebar-avatar").textContent = init;
  document.getElementById("topbar-avatar").textContent = init;
  document.getElementById("sidebar-user-name").textContent = user.full_name;
  document.getElementById("sidebar-user-role").textContent = user.role === "admin" ? "Administrador" : "Vendedor";
  document.getElementById("topbar-user-name").textContent = user.full_name.split(" ")[0];
}

function updateAlerts(lowStockProducts = [], recentActivity = [], pendingCount = 0) {
  const lowBadge = document.getElementById("nav-lowstock-badge");
  const pendBadge = document.getElementById("nav-pending-badge");
  const notifDot = document.getElementById("notif-dot");
  const notifLabel = document.getElementById("notif-count-label");
  const notifList = document.getElementById("notif-list");

  if (lowStockProducts.length > 0) {
    lowBadge.textContent = String(lowStockProducts.length);
    lowBadge.classList.remove("hidden");
  } else {
    lowBadge.classList.add("hidden");
  }

  if (pendingCount > 0) {
    pendBadge.textContent = String(pendingCount);
    pendBadge.classList.remove("hidden");
  } else {
    pendBadge.classList.add("hidden");
  }

  const totalAlerts = lowStockProducts.length;
  notifDot.classList.toggle("hidden", totalAlerts === 0);
  notifLabel.textContent = `${totalAlerts} alertas de stock`;

  const itemsHtml = [
    ...lowStockProducts.map(
      (p) => `
      <div class="notif-item">
        <strong style="color:var(--warning);">Stock bajo: ${escapeHtml(p.name)}</strong>
        <span class="muted">Disponible: ${p.stock} uds (mínimo ${p.min_stock})</span>
      </div>
    `
    ),
    ...recentActivity.slice(0, 4).map(
      (a) => `
      <div class="notif-item">
        <strong>${escapeHtml(a.action)}</strong>
        <span class="muted">${escapeHtml(a.detail)}</span>
      </div>
    `
    ),
  ];

  notifList.innerHTML = itemsHtml.join("") || `<div class="empty-state">Sin alertas recientes.</div>`;
}

async function navigateTo(viewName) {
  currentView = viewName;
  const meta = VIEW_META[viewName] || VIEW_META.dashboard;
  document.getElementById("topbar-title").textContent = meta.title;
  document.getElementById("topbar-subtitle").textContent = meta.subtitle;

  document.querySelectorAll(".sidebar-nav .nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });

  // Close mobile sidebar on navigate
  document.getElementById("app-shell").classList.remove("mobile-sidebar-open");
  document.getElementById("sidebar-backdrop").classList.add("hidden");

  const container = document.getElementById("view-container");
  try {
    if (viewName === "dashboard") await renderDashboardView(container, ctx);
    else if (viewName === "sales") await renderSalesView(container, ctx);
    else if (viewName === "users") await renderUsersView(container, ctx);
    else if (viewName === "inventory") await renderInventoryView(container, ctx);
    else if (viewName === "reports") await renderReportsView(container, ctx);
    else if (viewName === "accessibility") await renderAccessibilityView(container, ctx);
    announce(`Vista cargada: ${meta.title}`);
  } catch (err) {
    if (err.status !== 401) {
      container.innerHTML = `<div class="card"><div class="form-error">${escapeHtml(err.message)}</div></div>`;
    }
  }
}

async function showAppShell(user) {
  syncUserUI(user);
  document.getElementById("auth-screen").classList.add("hidden");
  document.getElementById("app-shell").classList.remove("hidden");
  await syncAccessibilityFromServer();
  navigateTo("dashboard");
}

function showAuthScreen() {
  currentUser = null;
  closeModal();
  closeDrawer();
  document.getElementById("app-shell").classList.add("hidden");
  document.getElementById("auth-screen").classList.remove("hidden");
}

async function bootstrap() {
  loadLocalAccessibilityPrefs();
  const savedTheme = localStorage.getItem("edilgass_theme") || "dark";
  applyTheme(savedTheme);

  const appShell = document.getElementById("app-shell");
  if (localStorage.getItem("edilgass_sidebar_collapsed") === "1") {
    appShell.classList.add("sidebar-collapsed");
  }

  document.getElementById("auth-theme-toggle")?.addEventListener("click", toggleTheme);
  document.getElementById("app-theme-toggle")?.addEventListener("click", toggleTheme);

  const openA11yModal = () =>
    openQuickAccessibilityModal(openModal, closeModal, () => {
      if (currentView === "accessibility") navigateTo("accessibility");
      if (currentView === "dashboard") requestAnimationFrame(() => repaintDashboardCharts());
    });
  document.getElementById("auth-a11y-btn")?.addEventListener("click", openA11yModal);
  document.getElementById("app-a11y-btn")?.addEventListener("click", openA11yModal);

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeModal();
      closeDrawer();
      document.getElementById("notif-panel")?.classList.add("hidden");
      return;
    }
    if (e.altKey && e.key.toLowerCase() === "a") {
      e.preventDefault();
      openA11yModal();
      return;
    }
    if (e.altKey && currentUser) {
      const viewShortcuts = {
        "1": "dashboard",
        "2": "sales",
        "3": "users",
        "4": "inventory",
        "5": "reports",
        "6": "accessibility",
      };
      if (viewShortcuts[e.key]) {
        e.preventDefault();
        navigateTo(viewShortcuts[e.key]);
      }
    }
  });

  document.getElementById("sidebar-collapse-btn")?.addEventListener("click", () => {
    appShell.classList.toggle("sidebar-collapsed");
    localStorage.setItem("edilgass_sidebar_collapsed", appShell.classList.contains("sidebar-collapsed") ? "1" : "0");
    setTimeout(() => repaintDashboardCharts(), 220);
  });

  document.getElementById("mobile-menu-btn")?.addEventListener("click", () => {
    appShell.classList.add("mobile-sidebar-open");
    document.getElementById("sidebar-backdrop").classList.remove("hidden");
  });

  document.getElementById("sidebar-backdrop")?.addEventListener("click", () => {
    appShell.classList.remove("mobile-sidebar-open");
    document.getElementById("sidebar-backdrop").classList.add("hidden");
  });

  document.querySelectorAll(".sidebar-nav .nav-item").forEach((btn) => {
    btn.addEventListener("click", () => navigateTo(btn.dataset.view));
  });

  document.getElementById("topbar-new-sale-btn")?.addEventListener("click", () => openNewSaleModal(ctx));

  document.getElementById("global-search-input")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      setSalesSearch(e.target.value.trim());
      navigateTo("sales");
    }
  });

  // Notifications dropdown
  const notifPanel = document.getElementById("notif-panel");
  document.getElementById("notif-toggle-btn")?.addEventListener("click", (e) => {
    e.stopPropagation();
    notifPanel.classList.toggle("hidden");
  });
  document.addEventListener("click", (e) => {
    if (!notifPanel.contains(e.target) && !e.target.closest("#notif-toggle-btn")) {
      notifPanel.classList.add("hidden");
    }
  });

  // Profile modal
  document.getElementById("profile-modal-btn")?.addEventListener("click", () => {
    if (!currentUser) return;
    openProfileModal(currentUser, {
      openModal,
      closeModal,
      onUserUpdated: (updated) => {
        setSession(getToken(), updated);
        syncUserUI(updated);
      },
    });
  });

  // Logout & 401 listener
  document.getElementById("logout-btn")?.addEventListener("click", () => logoutUser(showAuthScreen));
  window.addEventListener("edilgass:unauthorized", () => {
    showToast("Tu sesión expiró. Inicia sesión nuevamente.", "warning");
    showAuthScreen();
  });

  // Modal & drawer close handlers
  document.getElementById("modal-close-btn")?.addEventListener("click", closeModal);
  document.getElementById("modal-overlay")?.addEventListener("click", (e) => {
    if (e.target.id === "modal-overlay") closeModal();
  });
  document.getElementById("drawer-close-btn")?.addEventListener("click", closeDrawer);
  document.getElementById("drawer-overlay")?.addEventListener("click", (e) => {
    if (e.target.id === "drawer-overlay") closeDrawer();
  });

  window.addEventListener("resize", () => {
    if (currentView === "dashboard") repaintDashboardCharts();
  });

  initAuth((user) => showAppShell(user));

  // Restore session if token exists
  const token = getToken();
  const cachedUser = getStoredUser();
  if (token && cachedUser) {
    try {
      const me = await apiFetch("/api/auth/me");
      setSession(token, me.user);
      showAppShell(me.user);
    } catch {
      clearSession();
      showAuthScreen();
    }
  } else {
    showAuthScreen();
  }
}

bootstrap();
