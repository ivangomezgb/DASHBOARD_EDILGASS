import { apiFetch, downloadCsv, escapeHtml, formatCurrency, formatNumber, showToast } from "../api.js";
import { renderDonutChart, renderHorizontalBars } from "../charts.js";

let repRange = "30d";

export async function renderReportsView(container) {
  container.innerHTML = `
    <div class="section-toolbar no-print">
      <div class="segmented" id="rep-range-tabs">
        <button type="button" data-range="7d" class="${repRange === "7d" ? "active" : ""}">7 días</button>
        <button type="button" data-range="30d" class="${repRange === "30d" ? "active" : ""}">30 días</button>
        <button type="button" data-range="90d" class="${repRange === "90d" ? "active" : ""}">90 días</button>
        <button type="button" data-range="12m" class="${repRange === "12m" ? "active" : ""}">12 meses</button>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn btn-secondary btn-sm" id="rep-print-btn">Imprimir Reporte</button>
      </div>
    </div>

    <div class="kpi-grid" id="rep-kpis">
      <div class="kpi-card"><span class="muted">Generando reporte...</span></div>
    </div>

    <div class="grid-3-col no-print">
      <div class="card">
        <h3 class="card-title">Exportar Ventas</h3>
        <p class="card-subtitle" style="margin-bottom:14px;">Historial completo de facturas, clientes, vendedores y métodos de pago.</p>
        <button type="button" class="btn btn-primary btn-sm" id="dl-sales-csv">Descargar edilgass_ventas.csv</button>
      </div>
      <div class="card">
        <h3 class="card-title">Exportar Clientes</h3>
        <p class="card-subtitle" style="margin-bottom:14px;">Base de clientes nuevos y recurrentes con acumulado de compras.</p>
        <button type="button" class="btn btn-primary btn-sm" id="dl-customers-csv">Descargar edilgass_clientes.csv</button>
      </div>
      <div class="card">
        <h3 class="card-title">Exportar Inventario</h3>
        <p class="card-subtitle" style="margin-bottom:14px;">Catálogo completo de cilindros, recargas, accesorios y stock mínimo.</p>
        <button type="button" class="btn btn-primary btn-sm" id="dl-inventory-csv">Descargar edilgass_inventario.csv</button>
      </div>
    </div>

    <div class="grid-2-col">
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Ventas por Zona Geográfica</h3>
            <p class="card-subtitle">Distribución de ingresos por sector de cobertura</p>
          </div>
        </div>
        <div id="rep-zones-chart"></div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Ingresos por Categoría</h3>
            <p class="card-subtitle">Participación de cilindros, recargas y servicios</p>
          </div>
        </div>
        <div id="rep-cats-donut"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">Ranking de Desempeño por Vendedor</h3>
          <p class="card-subtitle">Pedidos efectivos, ingresos generados y ticket promedio</p>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Vendedor</th>
              <th>Rol</th>
              <th>Ventas Efectivas</th>
              <th>Ticket Promedio</th>
              <th>Ingresos Totales</th>
            </tr>
          </thead>
          <tbody id="rep-sellers-body"></tbody>
        </table>
      </div>
    </div>
  `;

  document.querySelectorAll("#rep-range-tabs button").forEach((btn) => {
    btn.addEventListener("click", () => {
      repRange = btn.dataset.range;
      renderReportsView(container);
    });
  });

  document.getElementById("rep-print-btn").addEventListener("click", () => window.print());
  document.getElementById("dl-sales-csv").addEventListener("click", () =>
    triggerDownload("/api/reports/export/sales.csv", "edilgass_ventas.csv")
  );
  document.getElementById("dl-customers-csv").addEventListener("click", () =>
    triggerDownload("/api/reports/export/customers.csv", "edilgass_clientes.csv")
  );
  document.getElementById("dl-inventory-csv").addEventListener("click", () =>
    triggerDownload("/api/reports/export/inventory.csv", "edilgass_inventario.csv")
  );

  const data = await apiFetch(`/api/reports/overview?range=${repRange}`);
  const s = data.summary;

  document.getElementById("rep-kpis").innerHTML = `
    <div class="kpi-card"><span class="kpi-label">Ingresos del Período</span><span class="kpi-value">${formatCurrency(s.total_revenue)}</span></div>
    <div class="kpi-card"><span class="kpi-label">Órdenes Totales</span><span class="kpi-value">${formatNumber(s.total_orders)}</span></div>
    <div class="kpi-card"><span class="kpi-label">Ticket Promedio</span><span class="kpi-value">${formatCurrency(s.avg_ticket)}</span></div>
    <div class="kpi-card"><span class="kpi-label">Órdenes Canceladas</span><span class="kpi-value" style="color:var(--danger);">${s.cancelled_orders}</span></div>
  `;

  renderHorizontalBars(document.getElementById("rep-zones-chart"), data.zone_breakdown, {
    labelKey: "zone",
    valueKey: "revenue",
    subKey: "sales_count",
  });

  renderDonutChart(document.getElementById("rep-cats-donut"), data.category_breakdown, "revenue", "category");

  const sellersBody = document.getElementById("rep-sellers-body");
  sellersBody.innerHTML = data.seller_leaderboard
    .map(
      (sel, idx) => `
    <tr>
      <td><strong>#${idx + 1}</strong></td>
      <td><strong>${escapeHtml(sel.full_name)}</strong></td>
      <td><span class="badge ${sel.role === "admin" ? "badge-orange" : "badge-info"}">${escapeHtml(sel.role)}</span></td>
      <td>${sel.sales_count}</td>
      <td>${formatCurrency(sel.avg_ticket)}</td>
      <td><strong>${formatCurrency(sel.revenue)}</strong></td>
    </tr>
  `
    )
    .join("");
}

async function triggerDownload(url, filename) {
  try {
    await downloadCsv(url, filename);
    showToast(`Descargado: ${filename}`, "success");
  } catch (err) {
    showToast(err.message, "error");
  }
}
