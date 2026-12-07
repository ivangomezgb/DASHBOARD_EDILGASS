import {
  apiFetch,
  downloadCsv,
  escapeHtml,
  formatCurrency,
  formatDate,
  initials,
  showToast,
  statusBadgeClass,
} from "../api.js";

const usersState = {
  tab: "customers", // "customers" | "staff"
  search: "",
  customer_type: "Todos",
  only_new_days: "",
};

export async function renderUsersView(container, ctx) {
  const isAdmin = ctx.getUser()?.role === "admin";

  container.innerHTML = `
    <div class="kpi-grid" id="users-kpis">
      <div class="kpi-card"><span class="muted">Cargando resumen de usuarios...</span></div>
    </div>

    <div class="section-toolbar">
      <div class="segmented" id="users-tabs">
        <button type="button" data-tab="customers" class="${usersState.tab === "customers" ? "active" : ""}">Clientes y Usuarios Nuevos</button>
        <button type="button" data-tab="staff" class="${usersState.tab === "staff" ? "active" : ""}">Equipo y Accesos</button>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" class="btn btn-secondary btn-sm" id="users-export-csv">Exportar Clientes CSV</button>
        ${
          usersState.tab === "customers"
            ? `<button type="button" class="btn btn-primary btn-sm" id="add-customer-btn">+ Nuevo Cliente</button>`
            : isAdmin
            ? `<button type="button" class="btn btn-primary btn-sm" id="add-staff-btn">+ Nuevo Usuario Staff</button>`
            : ""
        }
      </div>
    </div>

    <div id="users-tab-content"></div>
  `;

  document.querySelectorAll("#users-tabs button").forEach((btn) => {
    btn.addEventListener("click", () => {
      usersState.tab = btn.dataset.tab;
      renderUsersView(container, ctx);
    });
  });

  document.getElementById("users-export-csv").addEventListener("click", async () => {
    try {
      await downloadCsv("/api/reports/export/customers.csv", "edilgass_clientes.csv");
      showToast("CSV de clientes descargado", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("add-customer-btn")?.addEventListener("click", () => openCustomerModal(null, ctx, container));
  document.getElementById("add-staff-btn")?.addEventListener("click", () => openStaffModal(ctx, container));

  if (usersState.tab === "customers") {
    await renderCustomersTab(container, ctx);
  } else {
    await renderStaffTab(container, ctx);
  }
}

async function renderCustomersTab(container, ctx) {
  const content = document.getElementById("users-tab-content");
  content.innerHTML = `
    <div class="card" style="margin-bottom:16px;">
      <div class="filter-bar">
        <div class="filter-search">
          <input type="search" id="cust-search" placeholder="Buscar por nombre, correo, teléfono o zona..." value="${escapeHtml(usersState.search)}" />
        </div>
        <select id="cust-type">
          <option value="Todos">Todos los tipos</option>
          <option value="Residencial" ${usersState.customer_type === "Residencial" ? "selected" : ""}>Residencial</option>
          <option value="Comercial" ${usersState.customer_type === "Comercial" ? "selected" : ""}>Comercial</option>
          <option value="Industrial" ${usersState.customer_type === "Industrial" ? "selected" : ""}>Industrial</option>
        </select>
        <select id="cust-new-days">
          <option value="">Todos los registros</option>
          <option value="7" ${usersState.only_new_days === "7" ? "selected" : ""}>Nuevos (últimos 7 días)</option>
          <option value="30" ${usersState.only_new_days === "30" ? "selected" : ""}>Nuevos (últimos 30 días)</option>
        </select>
      </div>
    </div>

    <div class="card">
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Cliente</th>
              <th>Contacto</th>
              <th>Zona / Dirección</th>
              <th>Tipo</th>
              <th>Registro</th>
              <th>Compras</th>
              <th>Estado</th>
              <th>Acciones</th>
            </tr>
          </thead>
          <tbody id="cust-tbody"></tbody>
        </table>
      </div>
    </div>
  `;

  let timer;
  document.getElementById("cust-search").addEventListener("input", (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      usersState.search = e.target.value.trim();
      loadCustomers(ctx, container);
    }, 240);
  });

  document.getElementById("cust-type").addEventListener("change", (e) => {
    usersState.customer_type = e.target.value;
    loadCustomers(ctx, container);
  });

  document.getElementById("cust-new-days").addEventListener("change", (e) => {
    usersState.only_new_days = e.target.value;
    loadCustomers(ctx, container);
  });

  await loadCustomers(ctx, container);
}

async function loadCustomers(ctx, container) {
  const qs = new URLSearchParams();
  if (usersState.search) qs.set("search", usersState.search);
  if (usersState.customer_type !== "Todos") qs.set("customer_type", usersState.customer_type);
  if (usersState.only_new_days) qs.set("only_new_days", usersState.only_new_days);

  const data = await apiFetch(`/api/customers?${qs.toString()}`);
  const k = data.kpis;
  document.getElementById("users-kpis").innerHTML = `
    <div class="kpi-card">
      <span class="kpi-label">Total Clientes</span>
      <span class="kpi-value">${k.total_customers}</span>
      <span class="muted" style="font-size:12px;">Base comercial registrada</span>
    </div>
    <div class="kpi-card">
      <span class="kpi-label">Nuevos (7 días)</span>
      <span class="kpi-value" style="color:var(--brand-sky);">${k.new_7d}</span>
      <span class="muted" style="font-size:12px;">Captación semanal</span>
    </div>
    <div class="kpi-card">
      <span class="kpi-label">Nuevos (30 días)</span>
      <span class="kpi-value" style="color:var(--brand-orange);">${k.new_30d}</span>
      <span class="muted" style="font-size:12px;">Crecimiento mensual</span>
    </div>
    <div class="kpi-card">
      <span class="kpi-label">Clientes Activos</span>
      <span class="kpi-value" style="color:var(--success);">${k.active_customers}</span>
      <span class="muted" style="font-size:12px;">Habilitados para despacho</span>
    </div>
  `;

  const tbody = document.getElementById("cust-tbody");
  if (!data.items.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="empty-state">No hay clientes que coincidan con el filtro.</td></tr>`;
    return;
  }

  tbody.innerHTML = data.items
    .map(
      (c) => `
    <tr>
      <td>
        <div style="display:flex;align-items:center;gap:10px;">
          <div class="avatar sm">${initials(c.full_name)}</div>
          <div>
            <strong>${escapeHtml(c.full_name)}</strong>
            ${c.is_new_7d ? `<span class="badge badge-orange" style="margin-left:4px;">Nuevo</span>` : ""}
            ${c.priority_delivery ? `<span class="badge badge-info" style="margin-left:4px;">Prioritario</span>` : ""}
            ${
              c.accessibility_needs && c.accessibility_needs !== "Ninguna"
                ? `<div class="muted" style="font-size:11px;">Apoyo: ${escapeHtml(c.accessibility_needs)} · ${escapeHtml(c.preferred_contact || "Teléfono")}</div>`
                : ""
            }
          </div>
        </div>
      </td>
      <td>
        <div>${escapeHtml(c.email)}</div>
        <div class="muted" style="font-size:11.5px;">${escapeHtml(c.phone)}</div>
      </td>
      <td>
        <strong>Zona ${escapeHtml(c.zone)}</strong>
        <div class="muted" style="font-size:11.5px;">${escapeHtml(c.address)}</div>
      </td>
      <td><span class="badge ${statusBadgeClass(c.customer_type)}">${escapeHtml(c.customer_type)}</span></td>
      <td>${formatDate(c.created_at)}</td>
      <td>
        <strong>${formatCurrency(c.total_spent)}</strong>
        <div class="muted" style="font-size:11.5px;">${c.sales_count} pedidos</div>
      </td>
      <td><span class="badge ${statusBadgeClass(c.status)}">${escapeHtml(c.status)}</span></td>
      <td>
        <button type="button" class="btn btn-ghost btn-xs edit-cust-btn" data-id="${c.id}">Editar</button>
      </td>
    </tr>
  `
    )
    .join("");

  const byId = new Map(data.items.map((c) => [c.id, c]));
  tbody.querySelectorAll(".edit-cust-btn").forEach((btn) => {
    btn.addEventListener("click", () => openCustomerModal(byId.get(Number(btn.dataset.id)), ctx, container));
  });
}

async function renderStaffTab(container, ctx) {
  const isAdmin = ctx.getUser()?.role === "admin";
  const [custRes, staffRes] = await Promise.all([apiFetch("/api/customers"), apiFetch("/api/users")]);

  const k = custRes.kpis;
  document.getElementById("users-kpis").innerHTML = `
    <div class="kpi-card"><span class="kpi-label">Equipo Registrado</span><span class="kpi-value">${staffRes.items.length}</span><span class="muted" style="font-size:12px;">Usuarios con acceso al panel</span></div>
    <div class="kpi-card"><span class="kpi-label">Administradores</span><span class="kpi-value">${staffRes.items.filter((u) => u.role === "admin").length}</span><span class="muted" style="font-size:12px;">Control total</span></div>
    <div class="kpi-card"><span class="kpi-label">Vendedores</span><span class="kpi-value">${staffRes.items.filter((u) => u.role === "vendedor").length}</span><span class="muted" style="font-size:12px;">Operación comercial</span></div>
    <div class="kpi-card"><span class="kpi-label">Clientes Nuevos (30d)</span><span class="kpi-value" style="color:var(--brand-sky);">${k.new_30d}</span><span class="muted" style="font-size:12px;">Altas del mes</span></div>
  `;

  const content = document.getElementById("users-tab-content");
  content.innerHTML = `
    <div class="card">
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Usuario</th>
              <th>Correo / Teléfono</th>
              <th>Rol</th>
              <th>Último acceso</th>
              <th>Ventas</th>
              <th>Estado</th>
              ${isAdmin ? "<th>Gestión</th>" : ""}
            </tr>
          </thead>
          <tbody>
            ${staffRes.items
              .map(
                (u) => `
              <tr>
                <td>
                  <div style="display:flex;align-items:center;gap:10px;">
                    <div class="avatar sm">${initials(u.full_name)}</div>
                    <strong>${escapeHtml(u.full_name)}</strong>
                  </div>
                </td>
                <td>
                  <div>${escapeHtml(u.email)}</div>
                  <div class="muted" style="font-size:11.5px;">${escapeHtml(u.phone || "-")}</div>
                </td>
                <td><span class="badge ${u.role === "admin" ? "badge-orange" : "badge-info"}">${u.role === "admin" ? "Administrador" : "Vendedor"}</span></td>
                <td class="muted">${u.last_login ? formatDate(u.last_login) : "Sin ingreso"}</td>
                <td><strong>${formatCurrency(u.total_revenue)}</strong><div class="muted" style="font-size:11px;">${u.sales_count} ventas</div></td>
                <td><span class="badge ${u.is_active ? "badge-success" : "badge-danger"}">${u.is_active ? "Activo" : "Inactivo"}</span></td>
                ${
                  isAdmin
                    ? `<td>
                        <div style="display:flex;gap:6px;">
                          <button type="button" class="btn btn-ghost btn-xs toggle-role-btn" data-id="${u.id}" data-role="${u.role}">
                            ${u.role === "admin" ? "Hacer Vendedor" : "Hacer Admin"}
                          </button>
                          <button type="button" class="btn btn-ghost btn-xs toggle-active-btn" data-id="${u.id}" data-active="${u.is_active ? "1" : "0"}">
                            ${u.is_active ? "Desactivar" : "Activar"}
                          </button>
                        </div>
                      </td>`
                    : ""
                }
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  if (isAdmin) {
    content.querySelectorAll(".toggle-role-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const nextRole = btn.dataset.role === "admin" ? "vendedor" : "admin";
        try {
          await apiFetch(`/api/users/${btn.dataset.id}`, {
            method: "PATCH",
            body: JSON.stringify({ role: nextRole }),
          });
          showToast("Rol actualizado", "success");
          renderUsersView(container, ctx);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    content.querySelectorAll(".toggle-active-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const nextActive = btn.dataset.active !== "1";
        try {
          await apiFetch(`/api/users/${btn.dataset.id}`, {
            method: "PATCH",
            body: JSON.stringify({ is_active: nextActive }),
          });
          showToast(nextActive ? "Usuario activado" : "Usuario desactivado", "info");
          renderUsersView(container, ctx);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }
}

function openCustomerModal(customer, ctx, container) {
  const isEdit = Boolean(customer);
  const html = `
    <form id="customer-form">
      <div class="form-grid-2">
        <div class="field">
          <label>Nombre completo / Razón social</label>
          <input type="text" id="cf-name" required value="${escapeHtml(customer?.full_name || "")}" />
        </div>
        <div class="field">
          <label>Correo electrónico</label>
          <input type="email" id="cf-email" required value="${escapeHtml(customer?.email || "")}" />
        </div>
      </div>
      <div class="form-grid-2">
        <div class="field">
          <label>Teléfono</label>
          <input type="text" id="cf-phone" required value="${escapeHtml(customer?.phone || "")}" />
        </div>
        <div class="field">
          <label>Zona</label>
          <select id="cf-zone">
            ${["Norte", "Sur", "Centro", "Oriente", "Occidente"]
              .map((z) => `<option value="${z}" ${customer?.zone === z ? "selected" : ""}>${z}</option>`)
              .join("")}
          </select>
        </div>
      </div>
      <div class="field">
        <label>Dirección de entrega</label>
        <input type="text" id="cf-address" required value="${escapeHtml(customer?.address || "")}" />
      </div>
      <div class="form-grid-2">
        <div class="field">
          <label>Tipo de cliente</label>
          <select id="cf-type">
            ${["Residencial", "Comercial", "Industrial"]
              .map((t) => `<option value="${t}" ${customer?.customer_type === t ? "selected" : ""}>${t}</option>`)
              .join("")}
          </select>
        </div>
        <div class="field">
          <label>Estado</label>
          <select id="cf-status">
            <option value="Activo" ${customer?.status !== "Inactivo" ? "selected" : ""}>Activo</option>
            <option value="Inactivo" ${customer?.status === "Inactivo" ? "selected" : ""}>Inactivo</option>
          </select>
        </div>
      </div>
      <div class="form-grid-2">
        <div class="field">
          <label>Necesidad de accesibilidad / apoyo</label>
          <select id="cf-a11y-needs">
            ${["Ninguna", "Adulto mayor", "Movilidad reducida", "Discapacidad visual", "Discapacidad auditiva", "Lectura fácil"]
              .map(
                (n) =>
                  `<option value="${n}" ${(customer?.accessibility_needs || "Ninguna") === n ? "selected" : ""}>${n}</option>`
              )
              .join("")}
          </select>
        </div>
        <div class="field">
          <label>Canal de contacto preferido</label>
          <select id="cf-preferred-contact">
            ${["Teléfono", "Llamada asistida", "WhatsApp / Texto", "Correo electrónico"]
              .map(
                (ch) =>
                  `<option value="${ch}" ${(customer?.preferred_contact || "Teléfono") === ch ? "selected" : ""}>${ch}</option>`
              )
              .join("")}
          </select>
        </div>
      </div>
      <label style="display:inline-flex;align-items:center;gap:8px;font-size:13px;cursor:pointer;margin-bottom:8px;">
        <input type="checkbox" id="cf-priority-delivery" ${customer?.priority_delivery ? "checked" : ""} />
        <span>Habilitar entrega prioritaria y atención inclusiva en despachos</span>
      </label>
      <div id="cf-error" class="form-error hidden"></div>
      <div class="modal-footer">
        <button type="button" class="btn btn-ghost" id="cf-cancel">Cancelar</button>
        <button type="submit" class="btn btn-primary">${isEdit ? "Guardar cambios" : "Crear cliente"}</button>
      </div>
    </form>
  `;

  ctx.openModal(isEdit ? "Editar Cliente" : "Nuevo Cliente EDILGASS", html);
  document.getElementById("cf-cancel").addEventListener("click", ctx.closeModal);
  document.getElementById("customer-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("cf-error");
    errBox.classList.add("hidden");

    const payload = {
      full_name: document.getElementById("cf-name").value.trim(),
      email: document.getElementById("cf-email").value.trim(),
      phone: document.getElementById("cf-phone").value.trim(),
      zone: document.getElementById("cf-zone").value,
      address: document.getElementById("cf-address").value.trim(),
      customer_type: document.getElementById("cf-type").value,
      status: document.getElementById("cf-status").value,
      accessibility_needs: document.getElementById("cf-a11y-needs").value,
      preferred_contact: document.getElementById("cf-preferred-contact").value,
      priority_delivery: document.getElementById("cf-priority-delivery").checked,
    };

    try {
      if (isEdit) {
        await apiFetch(`/api/customers/${customer.id}`, { method: "PUT", body: JSON.stringify(payload) });
        showToast("Cliente actualizado", "success");
      } else {
        await apiFetch("/api/customers", { method: "POST", body: JSON.stringify(payload) });
        showToast("Nuevo cliente registrado", "success");
      }
      ctx.closeModal();
      renderUsersView(container, ctx);
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  });
}

function openStaffModal(ctx, container) {
  const html = `
    <form id="staff-form">
      <div class="form-grid-2">
        <div class="field">
          <label>Nombre completo</label>
          <input type="text" id="sf-name" required />
        </div>
        <div class="field">
          <label>Correo electrónico</label>
          <input type="email" id="sf-email" required />
        </div>
      </div>
      <div class="form-grid-2">
        <div class="field">
          <label>Teléfono</label>
          <input type="text" id="sf-phone" placeholder="+57 300 000 0000" />
        </div>
        <div class="field">
          <label>Rol</label>
          <select id="sf-role">
            <option value="vendedor">Vendedor</option>
            <option value="admin">Administrador</option>
          </select>
        </div>
      </div>
      <div class="field">
        <label>Contraseña temporal (mín. 6 caracteres)</label>
        <input type="password" id="sf-password" required minlength="6" />
      </div>
      <div id="sf-error" class="form-error hidden"></div>
      <div class="modal-footer">
        <button type="button" class="btn btn-ghost" id="sf-cancel">Cancelar</button>
        <button type="submit" class="btn btn-primary">Crear usuario</button>
      </div>
    </form>
  `;

  ctx.openModal("Nuevo Usuario de Equipo", html);
  document.getElementById("sf-cancel").addEventListener("click", ctx.closeModal);
  document.getElementById("staff-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("sf-error");
    errBox.classList.add("hidden");
    try {
      await apiFetch("/api/users", {
        method: "POST",
        body: JSON.stringify({
          full_name: document.getElementById("sf-name").value.trim(),
          email: document.getElementById("sf-email").value.trim(),
          phone: document.getElementById("sf-phone").value.trim(),
          role: document.getElementById("sf-role").value,
          password: document.getElementById("sf-password").value,
        }),
      });
      ctx.closeModal();
      showToast("Usuario agregado al equipo", "success");
      renderUsersView(container, ctx);
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  });
}
