import { apiFetch, downloadCsv, escapeHtml, formatCurrency, showToast } from "../api.js";

const invState = {
  search: "",
  category: "Todas",
  low_stock_only: false,
};

export async function renderInventoryView(container, ctx) {
  const isAdmin = ctx.getUser()?.role === "admin";

  container.innerHTML = `
    <div class="section-toolbar">
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
        <strong>Catálogo de Cilindros, Recargas y Servicios EDILGASS</strong>
        <span id="inv-low-pill"></span>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn btn-secondary btn-sm" id="inv-export-csv">Exportar Inventario CSV</button>
        ${isAdmin ? `<button type="button" class="btn btn-primary btn-sm" id="inv-new-prod-btn">+ Nuevo Producto</button>` : ""}
      </div>
    </div>

    <div class="card">
      <div class="filter-bar">
        <div class="filter-search">
          <input type="search" id="inv-search" placeholder="Buscar por SKU o nombre del producto..." value="${escapeHtml(invState.search)}" />
        </div>
        <select id="inv-category">
          <option value="Todas">Todas las categorías</option>
          <option value="Cilindros GLP" ${invState.category === "Cilindros GLP" ? "selected" : ""}>Cilindros GLP</option>
          <option value="Recargas" ${invState.category === "Recargas" ? "selected" : ""}>Recargas</option>
          <option value="Accesorios" ${invState.category === "Accesorios" ? "selected" : ""}>Accesorios</option>
          <option value="Servicios" ${invState.category === "Servicios" ? "selected" : ""}>Servicios</option>
        </select>
        <label style="display:inline-flex;align-items:center;gap:8px;font-size:13px;cursor:pointer;flex:0 0 auto;padding:6px 10px;">
          <input type="checkbox" id="inv-low-only" ${invState.low_stock_only ? "checked" : ""} />
          <span>Solo bajo stock</span>
        </label>
      </div>
    </div>

    <div class="card">
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>SKU</th>
              <th>Producto</th>
              <th>Categoría</th>
              <th>Precio Unit.</th>
              <th>Nivel de Stock</th>
              <th>Mínimo</th>
              ${isAdmin ? "<th>Ajuste / Edición</th>" : ""}
            </tr>
          </thead>
          <tbody id="inv-tbody"></tbody>
        </table>
      </div>
    </div>
  `;

  let timer;
  document.getElementById("inv-search").addEventListener("input", (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      invState.search = e.target.value.trim();
      loadProducts(container, ctx);
    }, 240);
  });

  document.getElementById("inv-category").addEventListener("change", (e) => {
    invState.category = e.target.value;
    loadProducts(container, ctx);
  });

  document.getElementById("inv-low-only").addEventListener("change", (e) => {
    invState.low_stock_only = e.target.checked;
    loadProducts(container, ctx);
  });

  document.getElementById("inv-export-csv").addEventListener("click", async () => {
    try {
      await downloadCsv("/api/reports/export/inventory.csv", "edilgass_inventario.csv");
      showToast("CSV de inventario descargado", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("inv-new-prod-btn")?.addEventListener("click", () => openProductModal(null, container, ctx));

  await loadProducts(container, ctx);
}

async function loadProducts(container, ctx) {
  const isAdmin = ctx.getUser()?.role === "admin";
  const qs = new URLSearchParams();
  if (invState.search) qs.set("search", invState.search);
  if (invState.category !== "Todas") qs.set("category", invState.category);
  if (invState.low_stock_only) qs.set("low_stock_only", "true");

  const data = await apiFetch(`/api/products?${qs.toString()}`);

  const pill = document.getElementById("inv-low-pill");
  if (pill) {
    pill.innerHTML =
      data.low_stock_count > 0
        ? `<span class="badge badge-warning">${data.low_stock_count} productos bajo stock</span>`
        : `<span class="badge badge-success">Stock saludable</span>`;
  }

  const tbody = document.getElementById("inv-tbody");
  if (!data.items.length) {
    tbody.innerHTML = `<tr><td colspan="${isAdmin ? 7 : 6}" class="empty-state">No hay productos que coincidan con la búsqueda.</td></tr>`;
    return;
  }

  tbody.innerHTML = data.items
    .map((p) => {
      const isService = p.category === "Servicios";
      const targetMax = Math.max(p.min_stock * 3, p.stock, 20);
      const pct = isService ? 100 : Math.min(100, Math.max(4, Math.round((p.stock / targetMax) * 100)));
      const barColor = p.low_stock ? "var(--danger)" : p.stock <= p.min_stock * 1.4 ? "var(--warning)" : "var(--success)";

      return `
        <tr>
          <td><code>${escapeHtml(p.sku)}</code></td>
          <td>
            <strong>${escapeHtml(p.name)}</strong>
            <div class="muted" style="font-size:11.5px;">${escapeHtml(p.description || "")}</div>
          </td>
          <td><span class="badge badge-neutral">${escapeHtml(p.category)}</span></td>
          <td><strong>${formatCurrency(p.unit_price)}</strong></td>
          <td>
            ${
              isService
                ? `<span class="badge badge-info">Ilimitado</span>`
                : `<div class="stock-bar-wrap">
                     <div class="stock-track"><div class="stock-fill" style="width:${pct}%;background:${barColor};"></div></div>
                     <strong style="color:${p.low_stock ? "var(--danger)" : "inherit"};">${p.stock}</strong>
                   </div>`
            }
          </td>
          <td class="muted">${isService ? "-" : p.min_stock}</td>
          ${
            isAdmin
              ? `<td>
                  <div style="display:flex;gap:6px;align-items:center;">
                    ${
                      !isService
                        ? `<button type="button" class="btn btn-ghost btn-xs adj-stock-btn" data-id="${p.id}" data-delta="-1" title="Restar 1">-1</button>
                           <button type="button" class="btn btn-ghost btn-xs adj-stock-btn" data-id="${p.id}" data-delta="5" title="Sumar 5">+5</button>`
                        : ""
                    }
                    <button type="button" class="btn btn-ghost btn-xs edit-prod-btn" data-id="${p.id}">Editar</button>
                  </div>
                </td>`
              : ""
          }
        </tr>
      `;
    })
    .join("");

  if (isAdmin) {
    tbody.querySelectorAll(".adj-stock-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await apiFetch(`/api/products/${btn.dataset.id}/stock`, {
            method: "PATCH",
            body: JSON.stringify({ delta: Number(btn.dataset.delta) }),
          });
          showToast("Stock actualizado", "success");
          loadProducts(container, ctx);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    const byId = new Map(data.items.map((p) => [p.id, p]));
    tbody.querySelectorAll(".edit-prod-btn").forEach((btn) => {
      btn.addEventListener("click", () => openProductModal(byId.get(Number(btn.dataset.id)), container, ctx));
    });
  }
}

function openProductModal(product, container, ctx) {
  const isEdit = Boolean(product);
  const html = `
    <form id="prod-form">
      <div class="form-grid-2">
        <div class="field">
          <label>SKU</label>
          <input type="text" id="pf-sku" required value="${escapeHtml(product?.sku || "")}" placeholder="EDG-CIL-50" />
        </div>
        <div class="field">
          <label>Categoría</label>
          <select id="pf-cat">
            ${["Cilindros GLP", "Recargas", "Accesorios", "Servicios"]
              .map((c) => `<option value="${c}" ${product?.category === c ? "selected" : ""}>${c}</option>`)
              .join("")}
          </select>
        </div>
      </div>
      <div class="field">
        <label>Nombre del producto</label>
        <input type="text" id="pf-name" required value="${escapeHtml(product?.name || "")}" />
      </div>
      <div class="field">
        <label>Descripción</label>
        <input type="text" id="pf-desc" value="${escapeHtml(product?.description || "")}" />
      </div>
      <div class="form-grid-2">
        <div class="field">
          <label>Precio unitario</label>
          <input type="number" id="pf-price" min="1" step="100" required value="${product?.unit_price || ""}" />
        </div>
        <div class="field">
          <label>Stock actual</label>
          <input type="number" id="pf-stock" min="0" required value="${product?.stock ?? 0}" />
        </div>
      </div>
      <div class="field">
        <label>Stock mínimo (alerta)</label>
        <input type="number" id="pf-min" min="0" required value="${product?.min_stock ?? 5}" />
      </div>
      <div id="pf-error" class="form-error hidden"></div>
      <div class="modal-footer">
        <button type="button" class="btn btn-ghost" id="pf-cancel">Cancelar</button>
        <button type="submit" class="btn btn-primary">${isEdit ? "Guardar cambios" : "Crear producto"}</button>
      </div>
    </form>
  `;

  ctx.openModal(isEdit ? "Editar Producto" : "Nuevo Producto EDILGASS", html);
  document.getElementById("pf-cancel").addEventListener("click", ctx.closeModal);
  document.getElementById("prod-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("pf-error");
    errBox.classList.add("hidden");

    const payload = {
      sku: document.getElementById("pf-sku").value.trim(),
      category: document.getElementById("pf-cat").value,
      name: document.getElementById("pf-name").value.trim(),
      description: document.getElementById("pf-desc").value.trim(),
      unit_price: Number(document.getElementById("pf-price").value),
      stock: Number(document.getElementById("pf-stock").value),
      min_stock: Number(document.getElementById("pf-min").value),
    };

    try {
      if (isEdit) {
        await apiFetch(`/api/products/${product.id}`, { method: "PUT", body: JSON.stringify(payload) });
        showToast("Producto actualizado", "success");
      } else {
        await apiFetch("/api/products", { method: "POST", body: JSON.stringify(payload) });
        showToast("Producto agregado al catálogo", "success");
      }
      ctx.closeModal();
      loadProducts(container, ctx);
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  });
}
