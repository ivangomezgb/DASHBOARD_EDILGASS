import {
  apiFetch,
  escapeHtml,
  formatCurrency,
  formatDate,
  formatNumber,
  initials,
  statusBadgeClass,
} from "../api.js";
import {
  renderAreaChart,
  renderDonutChart,
  renderHorizontalBars,
  renderSparkline,
} from "../charts.js";

let currentRange = "30d";
let lastData = null;

function deltaHtml(delta) {
  const val = Number(delta || 0);
  const up = val >= 0;
  return `<span class="delta-pill ${up ? "up" : "down"}">${up ? "▲" : "▼"} ${Math.abs(val)}%</span>`;
}

export async function renderDashboardView(container, ctx) {
  container.innerHTML = `
    <div class="section-toolbar">
      <div>
        <strong>Indicadores Comerciales EDILGASS</strong>
        <span class="muted" style="margin-left:8px;font-size:12.5px;">Comparativa automática contra el período anterior</span>
      </div>
      <div class="segmented" id="dash-range-tabs">
        <button type="button" data-range="7d" class="${currentRange === "7d" ? "active" : ""}">7 días</button>
        <button type="button" data-range="30d" class="${currentRange === "30d" ? "active" : ""}">30 días</button>
        <button type="button" data-range="90d" class="${currentRange === "90d" ? "active" : ""}">90 días</button>
        <button type="button" data-range="12m" class="${currentRange === "12m" ? "active" : ""}">12 meses</button>
      </div>
    </div>

    <div class="kpi-grid" id="dash-kpis">
      <div class="kpi-card"><span class="muted">Cargando métricas...</span></div>
    </div>

    <div class="grid-main-charts">
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Evolución de Ventas e Ingresos</h3>
            <p class="card-subtitle">Ingresos acumulados por fecha (excluye ventas canceladas)</p>
          </div>
          <button type="button" class="btn btn-ghost btn-sm" id="dash-go-sales-btn">Ver todas las ventas →</button>
        </div>
        <div class="chart-canvas-wrap">
          <canvas id="dash-sales-canvas"></canvas>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Métodos de Pago</h3>
            <p class="card-subtitle">Distribución de ingresos en el período</p>
          </div>
        </div>
        <div id="dash-payment-donut"></div>
      </div>
    </div>

    <div class="grid-2-col">
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Productos Más Vendidos</h3>
            <p class="card-subtitle">Top cilindros, recargas y servicios por ingreso</p>
          </div>
        </div>
        <div id="dash-top-products"></div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Clientes y Usuarios Nuevos Recientes</h3>
            <p class="card-subtitle">Últimas altas registradas en el sistema</p>
          </div>
          <button type="button" class="btn btn-ghost btn-sm" id="dash-go-users-btn">Ver todos →</button>
        </div>
        <div id="dash-new-customers" class="mini-list"></div>
      </div>
    </div>

    <div class="grid-main-charts">
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Últimas Ventas (clic para ver detalle)</h3>
            <p class="card-subtitle">Pedidos más recientes registrados por el equipo</p>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Factura</th>
                <th>Cliente</th>
                <th>Vendedor</th>
                <th>Método</th>
                <th>Estado</th>
                <th>Total</th>
              </tr>
            </thead>
            <tbody id="dash-recent-sales-body"></tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Alertas de Inventario y Actividad</h3>
            <p class="card-subtitle">Productos bajo mínimo y eventos recientes</p>
          </div>
        </div>
        <div id="dash-alerts-list" class="mini-list"></div>
      </div>
    </div>
  `;

  document.querySelectorAll("#dash-range-tabs button").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentRange = btn.dataset.range;
      renderDashboardView(container, ctx);
    });
  });

  document.getElementById("dash-go-sales-btn")?.addEventListener("click", () => ctx.navigate("sales"));
  document.getElementById("dash-go-users-btn")?.addEventListener("click", () => ctx.navigate("users"));

  const data = await apiFetch(`/api/dashboard/summary?range=${currentRange}`);
  lastData = data;
  ctx.updateAlerts(data.low_stock_products, data.recent_activity, data.kpis.pending_orders_count);
  paintDashboard(data, ctx);
}

export function repaintDashboardCharts() {
  if (!lastData) return;
  const canvas = document.getElementById("dash-sales-canvas");
  if (canvas) {
    renderAreaChart(canvas, lastData.sales_series);
  }
}

function paintDashboard(data, ctx) {
  const { kpis, sales_series, payment_breakdown, top_products, recent_sales, recent_customers, low_stock_products } = data;
  const revSpark = sales_series.slice(-10).map((p) => p.revenue);
  const cntSpark = sales_series.slice(-10).map((p) => p.count);

  const kpiWrap = document.getElementById("dash-kpis");
  kpiWrap.innerHTML = `
    <div class="kpi-card">
      <div class="kpi-top">
        <span class="kpi-label">Ingresos Totales</span>
        <span class="kpi-icon sky">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>
        </span>
      </div>
      <div class="kpi-value-row">
        <span class="kpi-value">${formatCurrency(kpis.total_revenue)}</span>
        <svg class="kpi-spark" id="spark-rev"></svg>
      </div>
      <div class="kpi-footer">
        ${deltaHtml(kpis.revenue_delta_pct)}
        <span>vs período anterior</span>
      </div>
    </div>

    <div class="kpi-card">
      <div class="kpi-top">
        <span class="kpi-label">Ventas Realizadas</span>
        <span class="kpi-icon green">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
        </span>
      </div>
      <div class="kpi-value-row">
        <span class="kpi-value">${formatNumber(kpis.total_sales)}</span>
        <svg class="kpi-spark" id="spark-cnt"></svg>
      </div>
      <div class="kpi-footer">
        ${deltaHtml(kpis.sales_delta_pct)}
        <span>${kpis.completed_sales} completadas</span>
      </div>
    </div>

    <div class="kpi-card">
      <div class="kpi-top">
        <span class="kpi-label">Usuarios / Clientes Nuevos</span>
        <span class="kpi-icon orange">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4"/><line x1="20" y1="8" x2="20" y2="14"/><line x1="23" y1="11" x2="17" y2="11"/></svg>
        </span>
      </div>
      <div class="kpi-value-row">
        <span class="kpi-value">${formatNumber(kpis.new_customers)}</span>
        <span class="badge badge-orange">+${kpis.new_staff_users} staff</span>
      </div>
      <div class="kpi-footer">
        ${deltaHtml(kpis.new_customers_delta_pct)}
        <span>${kpis.total_customers} clientes totales</span>
      </div>
    </div>

    <div class="kpi-card">
      <div class="kpi-top">
        <span class="kpi-label">Ticket Promedio</span>
        <span class="kpi-icon purple">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>
        </span>
      </div>
      <div class="kpi-value-row">
        <span class="kpi-value">${formatCurrency(kpis.avg_ticket)}</span>
        <span class="badge ${kpis.low_stock_count > 0 ? "badge-warning" : "badge-success"}">${kpis.low_stock_count} bajo stock</span>
      </div>
      <div class="kpi-footer">
        ${deltaHtml(kpis.avg_ticket_delta_pct)}
        <span>${kpis.pending_orders_count} en ruta / pendientes</span>
      </div>
    </div>
  `;

  renderSparkline(document.getElementById("spark-rev"), revSpark, "#0ea5e9");
  renderSparkline(document.getElementById("spark-cnt"), cntSpark, "#10b981");

  renderAreaChart(document.getElementById("dash-sales-canvas"), sales_series);
  renderDonutChart(document.getElementById("dash-payment-donut"), payment_breakdown, "total", "method");
  renderHorizontalBars(document.getElementById("dash-top-products"), top_products, {
    labelKey: "name",
    valueKey: "revenue",
    subKey: "quantity",
  });

  // Recent Customers
  const custEl = document.getElementById("dash-new-customers");
  if (!recent_customers.length) {
    custEl.innerHTML = `<div class="empty-state">Sin clientes registrados.</div>`;
  } else {
    custEl.innerHTML = recent_customers
      .map(
        (c) => `
      <div class="mini-list-item">
        <div class="mini-list-left">
          <div class="avatar">${initials(c.full_name)}</div>
          <div>
            <strong>${escapeHtml(c.full_name)}</strong>
            <span>${escapeHtml(c.zone)} · ${escapeHtml(c.customer_type)}</span>
          </div>
        </div>
        <div style="text-align:right;">
          <span class="badge badge-info">Nuevo</span>
          <div class="muted" style="font-size:11px;margin-top:3px;">${formatDate(c.created_at)}</div>
        </div>
      </div>
    `
      )
      .join("");
  }

  // Recent Sales
  const salesBody = document.getElementById("dash-recent-sales-body");
  if (!recent_sales.length) {
    salesBody.innerHTML = `<tr><td colspan="6" class="empty-state">No hay ventas registradas.</td></tr>`;
  } else {
    salesBody.innerHTML = recent_sales
      .map(
        (s) => `
      <tr class="clickable" data-sale-id="${s.id}">
        <td><strong>${escapeHtml(s.invoice_number)}</strong><div class="muted" style="font-size:11px;">${formatDate(s.created_at)}</div></td>
        <td>${escapeHtml(s.customer_name)}<div class="muted" style="font-size:11px;">Zona ${escapeHtml(s.customer_zone)}</div></td>
        <td>${escapeHtml(s.seller_name)}</td>
        <td>${escapeHtml(s.payment_method)}</td>
        <td><span class="badge ${statusBadgeClass(s.status)}">${escapeHtml(s.status)}</span></td>
        <td><strong>${formatCurrency(s.total)}</strong></td>
      </tr>
    `
      )
      .join("");

    salesBody.querySelectorAll("tr[data-sale-id]").forEach((tr) => {
      tr.addEventListener("click", () => ctx.openSaleDetail(Number(tr.dataset.saleId)));
    });
  }

  // Low stock + activity
  const alertsEl = document.getElementById("dash-alerts-list");
  const alertCards = low_stock_products.map(
    (p) => `
    <div class="mini-list-item">
      <div class="mini-list-left">
        <span class="badge badge-warning">Stock bajo</span>
        <div>
          <strong>${escapeHtml(p.name)}</strong>
          <span>SKU ${escapeHtml(p.sku)} · Mínimo ${p.min_stock}</span>
        </div>
      </div>
      <strong>${p.stock} uds</strong>
    </div>
  `
  );
  const actCards = data.recent_activity.slice(0, 3).map(
    (a) => `
    <div class="mini-list-item">
      <div class="mini-list-left">
        <span class="badge badge-neutral">Log</span>
        <div>
          <strong>${escapeHtml(a.action)}</strong>
          <span>${escapeHtml(a.detail)}</span>
        </div>
      </div>
    </div>
  `
  );
  alertsEl.innerHTML = [...alertCards, ...actCards].join("") || `<div class="empty-state">Sin alertas activas.</div>`;
}
