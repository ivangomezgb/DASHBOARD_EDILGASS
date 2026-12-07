import {
  apiFetch,
  downloadCsv,
  escapeHtml,
  formatCurrency,
  formatDateTime,
  showToast,
  statusBadgeClass,
} from "../api.js";

const salesState = {
  search: "",
  status: "Todos",
  payment_method: "Todos",
  date_from: "",
  date_to: "",
  page: 1,
};

export function setSalesSearch(term) {
  salesState.search = term || "";
  salesState.page = 1;
}

export async function renderSalesView(container, ctx) {
  container.innerHTML = `
    <div class="section-toolbar">
      <div style="display:flex;gap:10px;flex-wrap:wrap;" id="sales-summary-pills"></div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn btn-secondary btn-sm" id="sales-export-csv-btn">Exportar CSV</button>
        <button type="button" class="btn btn-primary btn-sm" id="sales-new-btn">+ Registrar Venta</button>
      </div>
    </div>

    <div class="card">
      <div class="filter-bar">
        <div class="filter-search">
          <input type="search" id="sales-filter-search" placeholder="Buscar por factura, cliente o vendedor..." value="${escapeHtml(salesState.search)}" />
        </div>
        <select id="sales-filter-status">
          <option value="Todos">Todos los estados</option>
          <option value="Completada" ${salesState.status === "Completada" ? "selected" : ""}>Completada</option>
          <option value="En Ruta" ${salesState.status === "En Ruta" ? "selected" : ""}>En Ruta</option>
          <option value="Pendiente" ${salesState.status === "Pendiente" ? "selected" : ""}>Pendiente</option>
          <option value="Cancelada" ${salesState.status === "Cancelada" ? "selected" : ""}>Cancelada</option>
        </select>
        <select id="sales-filter-method">
          <option value="Todos">Todos los pagos</option>
          <option value="Efectivo" ${salesState.payment_method === "Efectivo" ? "selected" : ""}>Efectivo</option>
          <option value="Transferencia" ${salesState.payment_method === "Transferencia" ? "selected" : ""}>Transferencia</option>
          <option value="Tarjeta" ${salesState.payment_method === "Tarjeta" ? "selected" : ""}>Tarjeta</option>
          <option value="Crédito" ${salesState.payment_method === "Crédito" ? "selected" : ""}>Crédito</option>
        </select>
        <input type="date" id="sales-filter-from" value="${escapeHtml(salesState.date_from)}" title="Desde" />
        <input type="date" id="sales-filter-to" value="${escapeHtml(salesState.date_to)}" title="Hasta" />
        <div class="filter-actions">
          <button type="button" class="btn btn-ghost btn-sm" id="sales-clear-filters">Limpiar</button>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Factura</th>
              <th>Fecha</th>
              <th>Cliente</th>
              <th>Vendedor</th>
              <th>Ítems</th>
              <th>Método</th>
              <th>Estado</th>
              <th>Total</th>
              <th>Acciones</th>
            </tr>
          </thead>
          <tbody id="sales-table-body">
            <tr><td colspan="9" class="empty-state">Cargando ventas...</td></tr>
          </tbody>
        </table>
      </div>
      <div id="sales-pagination" class="pagination"></div>
    </div>
  `;

  let debounceTimer;
  document.getElementById("sales-filter-search").addEventListener("input", (e) => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      salesState.search = e.target.value.trim();
      salesState.page = 1;
      loadSalesRows(ctx);
    }, 240);
  });

  ["sales-filter-status", "sales-filter-method", "sales-filter-from", "sales-filter-to"].forEach((id) => {
    document.getElementById(id).addEventListener("change", () => {
      salesState.status = document.getElementById("sales-filter-status").value;
      salesState.payment_method = document.getElementById("sales-filter-method").value;
      salesState.date_from = document.getElementById("sales-filter-from").value;
      salesState.date_to = document.getElementById("sales-filter-to").value;
      salesState.page = 1;
      loadSalesRows(ctx);
    });
  });

  document.getElementById("sales-clear-filters").addEventListener("click", () => {
    salesState.search = "";
    salesState.status = "Todos";
    salesState.payment_method = "Todos";
    salesState.date_from = "";
    salesState.date_to = "";
    salesState.page = 1;
    renderSalesView(container, ctx);
  });

  document.getElementById("sales-new-btn").addEventListener("click", () => openNewSaleModal(ctx));
  document.getElementById("sales-export-csv-btn").addEventListener("click", async () => {
    try {
      await downloadCsv("/api/reports/export/sales.csv", "edilgass_ventas.csv");
      showToast("Archivo CSV de ventas descargado", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  await loadSalesRows(ctx);
}

async function loadSalesRows(ctx) {
  const qs = new URLSearchParams({
    page: String(salesState.page),
    page_size: "10",
  });
  if (salesState.search) qs.set("search", salesState.search);
  if (salesState.status !== "Todos") qs.set("status", salesState.status);
  if (salesState.payment_method !== "Todos") qs.set("payment_method", salesState.payment_method);
  if (salesState.date_from) qs.set("date_from", salesState.date_from);
  if (salesState.date_to) qs.set("date_to", salesState.date_to);

  const data = await apiFetch(`/api/sales?${qs.toString()}`);
  const pills = document.getElementById("sales-summary-pills");
  if (pills) {
    pills.innerHTML = `
      <span class="badge badge-info">Total filtrado: ${formatCurrency(data.summary.total_amount)}</span>
      <span class="badge badge-success">${data.summary.completed_count} Completadas</span>
      <span class="badge badge-info">${data.summary.in_route_count} En Ruta</span>
      <span class="badge badge-warning">${data.summary.pending_count} Pendientes</span>
      <span class="badge badge-danger">${data.summary.cancelled_count} Canceladas</span>
    `;
  }

  const tbody = document.getElementById("sales-table-body");
  if (!tbody) return;

  if (!data.items.length) {
    tbody.innerHTML = `<tr><td colspan="9" class="empty-state">No se encontraron ventas con los filtros actuales.</td></tr>`;
  } else {
    tbody.innerHTML = data.items
      .map(
        (s) => `
      <tr class="clickable" data-sale-id="${s.id}">
        <td><strong>${escapeHtml(s.invoice_number)}</strong></td>
        <td class="muted">${formatDateTime(s.created_at)}</td>
        <td>
          <strong>${escapeHtml(s.customer_name)}</strong>
          <div class="muted" style="font-size:11px;">Zona ${escapeHtml(s.customer_zone)}</div>
        </td>
        <td>${escapeHtml(s.seller_name)}</td>
        <td>${s.items_count} uds</td>
        <td>${escapeHtml(s.payment_method)}</td>
        <td><span class="badge ${statusBadgeClass(s.status)}">${escapeHtml(s.status)}</span></td>
        <td><strong>${formatCurrency(s.total)}</strong></td>
        <td>
          <button type="button" class="btn btn-ghost btn-xs view-sale-btn" data-sale-id="${s.id}">Ver detalle</button>
        </td>
      </tr>
    `
      )
      .join("");

    tbody.querySelectorAll("tr[data-sale-id]").forEach((tr) => {
      tr.addEventListener("click", () => openSaleDetailDrawer(Number(tr.dataset.saleId), ctx));
    });
  }

  const pag = document.getElementById("sales-pagination");
  if (pag) {
    pag.innerHTML = `
      <span>Mostrando página ${data.page} de ${data.total_pages} (${data.total} ventas)</span>
      <div class="pagination-btns">
        <button type="button" class="btn btn-ghost btn-sm" id="sales-prev-page" ${data.page <= 1 ? "disabled" : ""}>Anterior</button>
        <button type="button" class="btn btn-ghost btn-sm" id="sales-next-page" ${data.page >= data.total_pages ? "disabled" : ""}>Siguiente</button>
      </div>
    `;
    document.getElementById("sales-prev-page")?.addEventListener("click", () => {
      if (salesState.page > 1) {
        salesState.page -= 1;
        loadSalesRows(ctx);
      }
    });
    document.getElementById("sales-next-page")?.addEventListener("click", () => {
      if (salesState.page < data.total_pages) {
        salesState.page += 1;
        loadSalesRows(ctx);
      }
    });
  }
}

export async function openSaleDetailDrawer(saleId, ctx) {
  const overlay = document.getElementById("drawer-overlay");
  const invoiceEl = document.getElementById("drawer-invoice");
  const bodyEl = document.getElementById("drawer-body");

  overlay.classList.remove("hidden");
  invoiceEl.textContent = "Cargando...";
  bodyEl.innerHTML = `<div class="empty-state">Cargando detalle de venta...</div>`;

  try {
    const sale = await apiFetch(`/api/sales/${saleId}`);
    invoiceEl.textContent = sale.invoice_number;

    const isAdmin = ctx.getUser()?.role === "admin";
    bodyEl.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
        <span class="badge ${statusBadgeClass(sale.status)}" style="font-size:13px;padding:5px 12px;">${escapeHtml(sale.status)}</span>
        <div class="no-print" style="display:flex;gap:8px;align-items:center;">
          <select id="drawer-status-select" style="width:auto;padding:6px 10px;font-size:12.5px;">
            <option value="Completada" ${sale.status === "Completada" ? "selected" : ""}>Completada</option>
            <option value="En Ruta" ${sale.status === "En Ruta" ? "selected" : ""}>En Ruta</option>
            <option value="Pendiente" ${sale.status === "Pendiente" ? "selected" : ""}>Pendiente</option>
            <option value="Cancelada" ${sale.status === "Cancelada" ? "selected" : ""}>Cancelada</option>
          </select>
          <button type="button" class="btn btn-secondary btn-sm" id="drawer-print-btn">Imprimir</button>
        </div>
      </div>

      ${
        sale.customer.priority_delivery ||
        (sale.customer.accessibility_needs && sale.customer.accessibility_needs !== "Ninguna")
          ? `<div class="priority-banner">
               <strong>Atención Inclusiva / Entrega Prioritaria</strong>
               <span>Apoyo requerido: ${escapeHtml(sale.customer.accessibility_needs || "Atención preferente")} · Canal preferido: ${escapeHtml(sale.customer.preferred_contact || "Teléfono")}</span>
             </div>`
          : ""
      }

      <div class="detail-block">
        <h4>Información del Cliente</h4>
        <div class="detail-kv"><span class="muted">Nombre</span><strong>${escapeHtml(sale.customer.full_name)}</strong></div>
        <div class="detail-kv"><span class="muted">Tipo / Zona</span><span>${escapeHtml(sale.customer.customer_type)} · ${escapeHtml(sale.customer.zone)}</span></div>
        <div class="detail-kv"><span class="muted">Teléfono</span><span>${escapeHtml(sale.customer.phone)}</span></div>
        <div class="detail-kv"><span class="muted">Entrega</span><span>${escapeHtml(sale.delivery_address)}</span></div>
      </div>

      <div class="detail-block">
        <h4>Datos de Facturación</h4>
        <div class="detail-kv"><span class="muted">Fecha</span><span>${formatDateTime(sale.created_at)}</span></div>
        <div class="detail-kv"><span class="muted">Vendedor</span><span>${escapeHtml(sale.seller.full_name)}</span></div>
        <div class="detail-kv"><span class="muted">Método de pago</span><strong>${escapeHtml(sale.payment_method)}</strong></div>
        ${sale.notes ? `<div class="detail-kv"><span class="muted">Notas</span><span>${escapeHtml(sale.notes)}</span></div>` : ""}
      </div>

      <div class="detail-block">
        <h4>Detalle de Productos</h4>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Producto</th>
                <th>Cant.</th>
                <th>Precio</th>
                <th>Total</th>
              </tr>
            </thead>
            <tbody>
              ${sale.items
                .map(
                  (it) => `
                <tr>
                  <td>
                    <strong>${escapeHtml(it.product_name)}</strong>
                    <div class="muted" style="font-size:11px;">${escapeHtml(it.sku || "")}</div>
                  </td>
                  <td>${it.quantity}</td>
                  <td>${formatCurrency(it.unit_price)}</td>
                  <td><strong>${formatCurrency(it.line_total)}</strong></td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="totals-box">
        <div class="totals-row"><span class="muted">Subtotal</span><span>${formatCurrency(sale.subtotal)}</span></div>
        <div class="totals-row"><span class="muted">IVA / Impuestos</span><span>${formatCurrency(sale.tax)}</span></div>
        <div class="totals-row grand"><span>Total</span><span>${formatCurrency(sale.total)}</span></div>
      </div>

      ${
        isAdmin
          ? `<div class="no-print" style="display:flex;justify-content:flex-end;">
               <button type="button" class="btn btn-danger btn-sm" id="drawer-delete-sale-btn">Eliminar venta</button>
             </div>`
          : ""
      }
    `;

    document.getElementById("drawer-print-btn")?.addEventListener("click", () => window.print());

    document.getElementById("drawer-status-select")?.addEventListener("change", async (e) => {
      try {
        await apiFetch(`/api/sales/${saleId}/status`, {
          method: "PATCH",
          body: JSON.stringify({ status: e.target.value }),
        });
        showToast("Estado de venta actualizado", "success");
        await openSaleDetailDrawer(saleId, ctx);
        ctx.refreshCurrentView();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    document.getElementById("drawer-delete-sale-btn")?.addEventListener("click", async () => {
      if (!confirm(`¿Eliminar definitivamente la factura ${sale.invoice_number}?`)) return;
      try {
        await apiFetch(`/api/sales/${saleId}`, { method: "DELETE" });
        overlay.classList.add("hidden");
        showToast("Venta eliminada y stock ajustado", "info");
        ctx.refreshCurrentView();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  } catch (err) {
    bodyEl.innerHTML = `<div class="form-error">${escapeHtml(err.message)}</div>`;
  }
}

export async function openNewSaleModal(ctx) {
  try {
    const [custRes, prodRes] = await Promise.all([
      apiFetch("/api/customers"),
      apiFetch("/api/products"),
    ]);

    const customers = custRes.items.filter((c) => c.status === "Activo");
    const products = prodRes.items.filter((p) => p.is_active);

    if (!customers.length || !products.length) {
      showToast("Necesitas al menos un cliente activo y un producto disponible.", "warning");
      return;
    }

    const custOptions = customers
      .map((c) => `<option value="${c.id}" data-address="${escapeHtml(c.address)}">${escapeHtml(c.full_name)} (${escapeHtml(c.zone)})</option>`)
      .join("");

    const prodOptions = products
      .map(
        (p) =>
          `<option value="${p.id}" data-price="${p.unit_price}" data-stock="${p.stock}" data-cat="${escapeHtml(p.category)}">${escapeHtml(p.name)} — ${formatCurrency(p.unit_price)} (Stock: ${p.category === "Servicios" ? "∞" : p.stock})</option>`
      )
      .join("");

    const html = `
      <form id="new-sale-form">
        <div class="form-grid-2">
          <div class="field">
            <label>Cliente</label>
            <select id="ns-customer" required>${custOptions}</select>
          </div>
          <div class="field">
            <label>Dirección de entrega</label>
            <input type="text" id="ns-address" value="${escapeHtml(customers[0].address)}" required />
          </div>
        </div>

        <div class="form-grid-2">
          <div class="field">
            <label>Método de pago</label>
            <select id="ns-method">
              <option value="Efectivo">Efectivo</option>
              <option value="Transferencia">Transferencia</option>
              <option value="Tarjeta">Tarjeta</option>
              <option value="Crédito">Crédito</option>
            </select>
          </div>
          <div class="field">
            <label>Estado inicial</label>
            <select id="ns-status">
              <option value="Completada">Completada</option>
              <option value="En Ruta">En Ruta</option>
              <option value="Pendiente">Pendiente</option>
            </select>
          </div>
        </div>

        <div class="field">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <label style="margin:0;">Productos EDILGASS</label>
            <button type="button" class="btn btn-ghost btn-xs" id="ns-add-line-btn">+ Agregar línea</button>
          </div>
          <div id="ns-lines"></div>
        </div>

        <div class="form-grid-2">
          <div class="field">
            <label>IVA (%)</label>
            <select id="ns-tax-rate">
              <option value="0">0% (Exento)</option>
              <option value="0.19">19% (IVA)</option>
            </select>
          </div>
          <div class="field">
            <label>Notas de despacho (opcional)</label>
            <input type="text" id="ns-notes" placeholder="Ej. Entregar en portería..." />
          </div>
        </div>

        <div class="totals-box">
          <div class="totals-row"><span class="muted">Subtotal</span><span id="ns-subtotal">$0</span></div>
          <div class="totals-row"><span class="muted">IVA</span><span id="ns-tax">$0</span></div>
          <div class="totals-row grand"><span>Total a Pagar</span><span id="ns-total">$0</span></div>
        </div>

        <div id="ns-error" class="form-error hidden" style="margin-top:12px;"></div>

        <div class="modal-footer">
          <button type="button" class="btn btn-ghost" id="ns-cancel-btn">Cancelar</button>
          <button type="submit" class="btn btn-primary" id="ns-submit-btn">Registrar Venta</button>
        </div>
      </form>
    `;

    ctx.openModal("Registrar Nueva Venta", html);

    const linesContainer = document.getElementById("ns-lines");
    const customerSelect = document.getElementById("ns-customer");
    const addressInput = document.getElementById("ns-address");
    const taxSelect = document.getElementById("ns-tax-rate");

    customerSelect.addEventListener("change", () => {
      const opt = customerSelect.selectedOptions[0];
      if (opt) addressInput.value = opt.dataset.address || "";
    });

    function recalcTotals() {
      let subtotal = 0;
      linesContainer.querySelectorAll(".sale-line-row").forEach((row) => {
        const sel = row.querySelector(".ns-prod");
        const qty = Math.max(1, Number(row.querySelector(".ns-qty").value || 1));
        const price = Number(sel.selectedOptions[0]?.dataset.price || 0);
        subtotal += price * qty;
      });
      const rate = Number(taxSelect.value || 0);
      const tax = subtotal * rate;
      const total = subtotal + tax;
      document.getElementById("ns-subtotal").textContent = formatCurrency(subtotal);
      document.getElementById("ns-tax").textContent = formatCurrency(tax);
      document.getElementById("ns-total").textContent = formatCurrency(total);
    }

    function addLine() {
      const row = document.createElement("div");
      row.className = "sale-line-row";
      row.innerHTML = `
        <select class="ns-prod">${prodOptions}</select>
        <input type="number" class="ns-qty" min="1" value="1" required />
        <button type="button" class="btn btn-ghost btn-xs ns-rm" title="Quitar">✕</button>
      `;
      row.querySelector(".ns-prod").addEventListener("change", recalcTotals);
      row.querySelector(".ns-qty").addEventListener("input", recalcTotals);
      row.querySelector(".ns-rm").addEventListener("click", () => {
        if (linesContainer.children.length > 1) {
          row.remove();
          recalcTotals();
        }
      });
      linesContainer.appendChild(row);
      recalcTotals();
    }

    addLine();
    taxSelect.addEventListener("change", recalcTotals);
    document.getElementById("ns-add-line-btn").addEventListener("click", addLine);
    document.getElementById("ns-cancel-btn").addEventListener("click", ctx.closeModal);

    document.getElementById("new-sale-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("ns-error");
      errBox.classList.add("hidden");

      const items = [];
      linesContainer.querySelectorAll(".sale-line-row").forEach((row) => {
        items.push({
          product_id: Number(row.querySelector(".ns-prod").value),
          quantity: Math.max(1, Number(row.querySelector(".ns-qty").value || 1)),
        });
      });

      const btn = document.getElementById("ns-submit-btn");
      btn.disabled = true;
      try {
        const created = await apiFetch("/api/sales", {
          method: "POST",
          body: JSON.stringify({
            customer_id: Number(customerSelect.value),
            delivery_address: addressInput.value.trim(),
            payment_method: document.getElementById("ns-method").value,
            status: document.getElementById("ns-status").value,
            tax_rate: Number(taxSelect.value || 0),
            notes: document.getElementById("ns-notes").value.trim(),
            items,
          }),
        });
        ctx.closeModal();
        showToast(`Factura ${created.invoice_number} registrada`, "success");
        ctx.refreshCurrentView();
        openSaleDetailDrawer(created.id, ctx);
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove("hidden");
      } finally {
        btn.disabled = false;
      }
    });
  } catch (err) {
    showToast(err.message, "error");
  }
}
