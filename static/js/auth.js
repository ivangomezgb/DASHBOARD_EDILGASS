import { apiFetch, clearSession, setSession, showToast } from "./api.js";

export function initAuth(onAuthenticated) {
  const tabs = document.querySelectorAll("[data-auth-tab]");
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");
  const loginError = document.getElementById("login-error");
  const registerError = document.getElementById("register-error");

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const mode = tab.dataset.authTab;
      loginForm.classList.toggle("hidden", mode !== "login");
      registerForm.classList.toggle("hidden", mode !== "register");
      loginError.classList.add("hidden");
      registerError.classList.add("hidden");
    });
  });

  document.getElementById("demo-admin-btn")?.addEventListener("click", () => {
    document.getElementById("login-email").value = "admin@edilgass.com";
    document.getElementById("login-password").value = "Admin123!";
    loginForm.requestSubmit();
  });

  document.getElementById("demo-seller-btn")?.addEventListener("click", () => {
    document.getElementById("login-email").value = "vendedor@edilgass.com";
    document.getElementById("login-password").value = "Ventas123!";
    loginForm.requestSubmit();
  });

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    loginError.classList.add("hidden");
    const btn = document.getElementById("login-submit-btn");
    btn.disabled = true;
    btn.textContent = "Verificando...";

    try {
      const email = document.getElementById("login-email").value.trim();
      const password = document.getElementById("login-password").value;
      const res = await apiFetch("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setSession(res.access_token, res.user);
      showToast(`Bienvenido, ${res.user.full_name}`, "success");
      onAuthenticated(res.user);
    } catch (err) {
      loginError.textContent = err.message;
      loginError.classList.remove("hidden");
    } finally {
      btn.disabled = false;
      btn.textContent = "Ingresar al sistema";
    }
  });

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    registerError.classList.add("hidden");
    const btn = document.getElementById("register-submit-btn");
    btn.disabled = true;
    btn.textContent = "Creando cuenta...";

    try {
      const full_name = document.getElementById("reg-name").value.trim();
      const email = document.getElementById("reg-email").value.trim();
      const phone = document.getElementById("reg-phone").value.trim();
      const password = document.getElementById("reg-password").value;

      const res = await apiFetch("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({ full_name, email, phone, password }),
      });
      setSession(res.access_token, res.user);
      showToast("Cuenta creada exitosamente", "success");
      onAuthenticated(res.user);
    } catch (err) {
      registerError.textContent = err.message;
      registerError.classList.remove("hidden");
    } finally {
      btn.disabled = false;
      btn.textContent = "Registrarme y entrar";
    }
  });
}

export function logoutUser(onLoggedOut) {
  clearSession();
  showToast("Sesión cerrada correctamente", "info");
  onLoggedOut();
}

export function openProfileModal(currentUser, { openModal, closeModal, onUserUpdated }) {
  const html = `
    <form id="profile-form">
      <div class="field">
        <label>Nombre completo</label>
        <input type="text" id="prof-name" required value="${currentUser.full_name.replace(/"/g, "&quot;")}" />
      </div>
      <div class="form-grid-2">
        <div class="field">
          <label>Correo</label>
          <input type="email" value="${currentUser.email}" disabled />
        </div>
        <div class="field">
          <label>Teléfono</label>
          <input type="text" id="prof-phone" value="${(currentUser.phone || "").replace(/"/g, "&quot;")}" />
        </div>
      </div>
      <button type="submit" class="btn btn-primary btn-sm">Guardar perfil</button>
    </form>

    <hr style="border:none;border-top:1px solid var(--border);margin:20px 0;" />

    <form id="password-form">
      <h4 style="margin:0 0 12px;font-size:14px;">Cambiar contraseña</h4>
      <div class="form-grid-2">
        <div class="field">
          <label>Contraseña actual</label>
          <input type="password" id="pwd-current" required />
        </div>
        <div class="field">
          <label>Nueva contraseña (mín. 6)</label>
          <input type="password" id="pwd-new" required minlength="6" />
        </div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-ghost" id="prof-cancel-btn">Cerrar</button>
        <button type="submit" class="btn btn-secondary">Actualizar contraseña</button>
      </div>
    </form>
  `;

  openModal("Mi Perfil y Seguridad", html);
  document.getElementById("prof-cancel-btn")?.addEventListener("click", closeModal);

  document.getElementById("profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const full_name = document.getElementById("prof-name").value.trim();
      const phone = document.getElementById("prof-phone").value.trim();
      const res = await apiFetch("/api/auth/profile", {
        method: "PUT",
        body: JSON.stringify({ full_name, phone }),
      });
      onUserUpdated(res.user);
      showToast("Perfil actualizado", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("password-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const current_password = document.getElementById("pwd-current").value;
      const new_password = document.getElementById("pwd-new").value;
      await apiFetch("/api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password, new_password }),
      });
      document.getElementById("pwd-current").value = "";
      document.getElementById("pwd-new").value = "";
      showToast("Contraseña actualizada correctamente", "success");
      closeModal();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
