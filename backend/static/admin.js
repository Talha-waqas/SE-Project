/* Velocity Admin Operations Console — XSS-safe DOM rendering & CSRF-protected API client */
(() => {
  "use strict";

  let csrfToken = null;
  let currentAdmin = null;
  let pendingDeleteProductId = null;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function refreshIcons() {
    if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }
  }

  async function apiFetch(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = { ...(options.headers || {}) };
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
    }
    if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && csrfToken) {
      headers["X-CSRF-Token"] = csrfToken;
    }
    const resp = await fetch(url, {
      method,
      headers,
      credentials: "same-origin",
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const err = new Error(data.title || "Request failed");
      err.status = resp.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  /* ================= LOGIN PAGE ================= */
  const loginForm = document.getElementById("adminLoginForm");
  if (loginForm) {
    const emailInput = document.getElementById("adminEmail");
    const pwInput = document.getElementById("adminPassword");
    const toggleBtn = document.getElementById("togglePasswordBtn");
    const alertBox = document.getElementById("loginAlert");
    const submitBtn = document.getElementById("loginSubmitBtn");
    const statusText = document.getElementById("loginStatus");
    const emailErr = document.getElementById("adminEmailError");
    const pwErr = document.getElementById("adminPasswordError");

    if (toggleBtn && pwInput) {
      toggleBtn.addEventListener("click", () => {
        const show = pwInput.type === "password";
        pwInput.type = show ? "text" : "password";
        toggleBtn.setAttribute("aria-pressed", String(show));
        toggleBtn.setAttribute("aria-label", show ? "Hide password" : "Show password");
      });
    }

    function clearFieldErrors() {
      [emailInput, pwInput].forEach((i) => i.removeAttribute("aria-invalid"));
      [emailErr, pwErr].forEach((p) => {
        p.textContent = "";
        p.hidden = true;
      });
      alertBox.hidden = true;
      alertBox.textContent = "";
    }

    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (submitBtn.getAttribute("aria-disabled") === "true") return;
      clearFieldErrors();

      const email = emailInput.value.trim();
      const password = pwInput.value;
      let bad = false;

      if (!email || !email.includes("@")) {
        emailInput.setAttribute("aria-invalid", "true");
        emailErr.textContent = "Enter your administrator email address.";
        emailErr.hidden = false;
        bad = true;
      }
      if (!password) {
        pwInput.setAttribute("aria-invalid", "true");
        pwErr.textContent = "Enter your password.";
        pwErr.hidden = false;
        bad = true;
      }
      if (bad) {
        (emailErr.hidden ? pwInput : emailInput).focus();
        return;
      }

      submitBtn.setAttribute("aria-disabled", "true");
      statusText.textContent = "Verifying credentials...";
      try {
        await apiFetch("/api/v1/admin/auth/login", {
          method: "POST",
          body: { email, password },
        });
        const params = new URLSearchParams(window.location.search);
        const nextPath = params.get("next");
        const safeNext = nextPath && nextPath.startsWith("/admin") ? nextPath : "/admin";
        window.location.assign(safeNext);
      } catch (err) {
        alertBox.textContent = err.message || "Sign-in failed.";
        alertBox.hidden = false;
        statusText.textContent = "";
        submitBtn.removeAttribute("aria-disabled");
      }
    });

    document.addEventListener("DOMContentLoaded", refreshIcons);
    return;
  }

  /* ================= DASHBOARD SHELL ================= */
  const adminShell = document.getElementById("adminShell");
  if (!adminShell) return;

  const sidebar = document.getElementById("adminSidebar");
  const backdrop = document.getElementById("drawerBackdrop");
  const openSidebarBtn = document.getElementById("openSidebarBtn");
  const closeSidebarBtn = document.getElementById("closeSidebarBtn");
  const globalToast = document.getElementById("globalToast");
  const viewHeading = document.getElementById("viewHeading");

  function showToast(msg, ok = true) {
    globalToast.textContent = msg;
    globalToast.className = "toast-banner" + (ok ? " is-success" : "");
    globalToast.hidden = false;
    if (ok) {
      setTimeout(() => {
        globalToast.hidden = true;
      }, 5000);
    }
  }

  function setDrawer(open) {
    sidebar.classList.toggle("open", open);
    backdrop.hidden = !open;
    if (openSidebarBtn) openSidebarBtn.setAttribute("aria-expanded", String(open));
  }

  if (openSidebarBtn) openSidebarBtn.addEventListener("click", () => setDrawer(true));
  if (closeSidebarBtn) closeSidebarBtn.addEventListener("click", () => setDrawer(false));
  if (backdrop) backdrop.addEventListener("click", () => setDrawer(false));

  function statusChip(status) {
    const span = el("span", "status-chip is-" + status.toLowerCase(), status);
    return span;
  }

  function isDesktop() {
    return window.matchMedia("(min-width: 992px)").matches;
  }

  function renderRecords(container, { columns, rows, emptyText, actionsBuilder }) {
    container.replaceChildren();
    if (!rows || rows.length === 0) {
      container.appendChild(el("p", "dialog-copy", emptyText));
      return;
    }

    if (isDesktop()) {
      const table = el("table", "data-table");
      const thead = el("thead");
      const headRow = el("tr");
      columns.forEach((c) => headRow.appendChild(el("th", "", c.label)));
      if (actionsBuilder) headRow.appendChild(el("th", "", "Actions"));
      thead.appendChild(headRow);
      table.appendChild(thead);

      const tbody = el("tbody");
      rows.forEach((row) => {
        const tr = el("tr");
        columns.forEach((c) => {
          const td = el("td", c.tabular ? "tabular" : "");
          const rendered = c.render ? c.render(row) : row[c.key];
          if (rendered instanceof Node) td.appendChild(rendered);
          else td.textContent = rendered ?? "-";
          tr.appendChild(td);
        });
        if (actionsBuilder) {
          const td = el("td");
          const wrap = el("div", "record-actions");
          actionsBuilder(row).forEach((btn) => wrap.appendChild(btn));
          td.appendChild(wrap);
          tr.appendChild(td);
        }
        tbody.appendChild(tr);
      });
      table.appendChild(tbody);
      container.appendChild(table);
      return;
    }

    rows.forEach((row) => {
      const card = el("div", "record-card");
      columns.forEach((c) => {
        const line = el("div", "record-row");
        line.appendChild(el("span", "record-label", c.label));
        const valSpan = el("span", c.tabular ? "tabular" : "");
        const rendered = c.render ? c.render(row) : row[c.key];
        if (rendered instanceof Node) valSpan.appendChild(rendered);
        else valSpan.textContent = rendered ?? "-";
        line.appendChild(valSpan);
        card.appendChild(line);
      });
      if (actionsBuilder) {
        const act = el("div", "record-actions");
        actionsBuilder(row).forEach((btn) => act.appendChild(btn));
        card.appendChild(act);
      }
      container.appendChild(card);
    });
  }

  /* ---- View Loading ---- */
  async function loadOverview() {
    const data = await apiFetch("/api/v1/admin/metrics");
    const t = data.totals;
    const kpiGrid = document.getElementById("kpiGrid");
    kpiGrid.replaceChildren();
    const cards = [
      ["Revenue", t.revenueFormatted],
      ["Total Orders", t.totalOrders],
      ["Active Sneakers", t.activeProducts],
      ["Inventory Units", t.totalInventoryUnits],
      ["Pending Orders", t.pendingOrders],
      ["Pre-Orders", t.activePreorders],
      ["Subscribers", t.activeSubscribers],
      ["Open Inquiries", t.openInquiries],
    ];
    cards.forEach(([label, value]) => {
      const c = el("div", "kpi-card");
      c.appendChild(el("div", "kpi-label", label));
      c.appendChild(el("div", "kpi-value", value));
      kpiGrid.appendChild(c);
    });

    const breakdown = document.getElementById("statusBreakdownList");
    breakdown.replaceChildren();
    if (!data.orderStatusBreakdown.length) {
      breakdown.appendChild(el("p", "dialog-copy", "No orders recorded yet."));
    } else {
      data.orderStatusBreakdown.forEach((item) => {
        const row = el("div", "breakdown-item");
        row.appendChild(statusChip(item.status));
        row.appendChild(el("strong", "tabular", item.count));
        breakdown.appendChild(row);
      });
    }

    renderRecords(document.getElementById("recentOrdersTable"), {
      columns: [
        { key: "orderRef", label: "Order", tabular: true },
        { key: "customerName", label: "Customer" },
        { key: "totalFormatted", label: "Total", tabular: true },
        { key: "status", label: "Status", render: (r) => statusChip(r.status) },
      ],
      rows: data.recentOrders,
      emptyText: "No recent orders.",
    });
  }

  async function loadProducts() {
    const q = document.getElementById("productSearchInput").value.trim();
    const cat = document.getElementById("productCategorySelect").value;
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (cat && cat !== "all") params.set("category", cat);
    const data = await apiFetch("/api/v1/admin/products?" + params.toString());
    const canEdit = ["SUPER_ADMIN", "EDITOR"].includes(currentAdmin.role);
    const canDelete = currentAdmin.role === "SUPER_ADMIN";

    renderRecords(document.getElementById("productsTableWrap"), {
      columns: [
        { key: "name", label: "Sneaker" },
        { key: "category", label: "Category" },
        { key: "priceFormatted", label: "Price", tabular: true },
        { key: "stockCount", label: "Stock", tabular: true },
        { key: "isActive", label: "State", render: (r) => statusChip(r.isActive ? "active" : "cancelled") },
      ],
      rows: data.items,
      emptyText: "No matching products.",
      actionsBuilder: canEdit
        ? (r) => {
            const btns = [];
            const editBtn = el("button", "btn btn-secondary btn-sm", "Edit");
            editBtn.type = "button";
            editBtn.addEventListener("click", () => openProductDialog(r));
            btns.push(editBtn);
            if (canDelete) {
              const delBtn = el("button", "btn btn-danger btn-sm", "Delete");
              delBtn.type = "button";
              delBtn.addEventListener("click", () => openDeleteDialog(r));
              btns.push(delBtn);
            }
            return btns;
          }
        : null,
    });
  }

  async function loadOrders() {
    const q = document.getElementById("orderSearchInput").value.trim();
    const status = document.getElementById("orderStatusSelect").value;
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (status && status !== "all") params.set("status", status);
    const data = await apiFetch("/api/v1/admin/orders?" + params.toString());
    const canOperate = ["SUPER_ADMIN", "OPERATOR"].includes(currentAdmin.role);

    renderRecords(document.getElementById("ordersTableWrap"), {
      columns: [
        { key: "orderRef", label: "Reference", tabular: true },
        { key: "customerName", label: "Customer" },
        { key: "customerEmail", label: "Email" },
        { key: "totalFormatted", label: "Total", tabular: true },
        { key: "status", label: "Status", render: (r) => statusChip(r.status) },
      ],
      rows: data.items,
      emptyText: "No orders match the current filter.",
      actionsBuilder: canOperate
        ? (r) => {
            const select = el("select", "toolbar-select");
            select.setAttribute("aria-label", "Update status for " + r.orderRef);
            ["confirmed", "processing", "shipped", "delivered", "cancelled"].forEach((s) => {
              const opt = el("option", "", s);
              opt.value = s;
              if (s === r.status) opt.selected = true;
              select.appendChild(opt);
            });
            select.addEventListener("change", async () => {
              try {
                await apiFetch(`/api/v1/admin/orders/${r.id}`, {
                  method: "PATCH",
                  body: { status: select.value },
                });
                showToast(`Updated ${r.orderRef} to ${select.value}.`);
                await loadOrders();
              } catch (err) {
                showToast(err.message, false);
              }
            });
            return [select];
          }
        : null,
    });
  }

  async function loadPreorders() {
    const data = await apiFetch("/api/v1/admin/preorders");
    renderRecords(document.getElementById("preordersTableWrap"), {
      columns: [
        { key: "preorderRef", label: "Ref", tabular: true },
        { key: "fullName", label: "Name" },
        { key: "email", label: "Email" },
        { key: "shoeSize", label: "US Size", tabular: true },
        { key: "status", label: "Status", render: (r) => statusChip(r.status) },
      ],
      rows: data.items,
      emptyText: "No V-Max Fusion pre-orders yet.",
    });
  }

  async function loadEngagement() {
    const [subs, inqs] = await Promise.all([
      apiFetch("/api/v1/admin/subscribers"),
      apiFetch("/api/v1/admin/inquiries"),
    ]);
    renderRecords(document.getElementById("subscribersTableWrap"), {
      columns: [
        { key: "email", label: "Subscriber Email" },
        { key: "status", label: "Status", render: (r) => statusChip(r.status) },
        { key: "createdAt", label: "Joined", tabular: true },
      ],
      rows: subs.items,
      emptyText: "No newsletter subscribers yet.",
    });
    renderRecords(document.getElementById("inquiriesTableWrap"), {
      columns: [
        { key: "inquiryRef", label: "Ref", tabular: true },
        { key: "name", label: "From" },
        { key: "topic", label: "Topic" },
        { key: "message", label: "Message" },
      ],
      rows: inqs.items,
      emptyText: "No support inquiries yet.",
    });
  }

  async function loadAuditLogs() {
    if (currentAdmin.role !== "SUPER_ADMIN") return;
    const action = document.getElementById("auditActionInput").value.trim();
    const params = new URLSearchParams();
    if (action) params.set("action", action);
    const data = await apiFetch("/api/v1/admin/audit-logs?" + params.toString());
    renderRecords(document.getElementById("auditTableWrap"), {
      columns: [
        { key: "createdAt", label: "Timestamp", tabular: true },
        { key: "actorEmail", label: "Actor" },
        { key: "actorRole", label: "Role" },
        { key: "action", label: "Action" },
        { key: "summary", label: "Summary" },
      ],
      rows: data.items,
      emptyText: "No audit events found.",
    });
  }

  async function loadSecurityView() {
    if (currentAdmin.role !== "SUPER_ADMIN") return;
    const data = await apiFetch("/api/v1/admin/admins");
    renderRecords(document.getElementById("adminsListWrap"), {
      columns: [
        { key: "fullName", label: "Name" },
        { key: "email", label: "Email" },
        { key: "role", label: "Role" },
        { key: "isActive", label: "Status", render: (r) => statusChip(r.isActive ? "active" : "cancelled") },
      ],
      rows: data.items,
      emptyText: "No admin accounts.",
    });
  }

  const VIEW_TITLES = {
    overview: "Overview",
    products: "Catalog & Inventory",
    orders: "Orders & Fulfillment",
    preorders: "Pre-Orders",
    engagement: "Subscribers & Inbox",
    audit: "Immutable Audit Logs",
    security: "Security & Team",
  };

  async function switchView(viewName) {
    document.querySelectorAll(".admin-view").forEach((v) => {
      v.hidden = v.id !== "view-" + viewName;
    });
    document.querySelectorAll(".nav-item").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === viewName);
    });
    viewHeading.textContent = VIEW_TITLES[viewName] || "Dashboard";
    setDrawer(false);

    try {
      if (viewName === "overview") await loadOverview();
      else if (viewName === "products") await loadProducts();
      else if (viewName === "orders") await loadOrders();
      else if (viewName === "preorders") await loadPreorders();
      else if (viewName === "engagement") await loadEngagement();
      else if (viewName === "audit") await loadAuditLogs();
      else if (viewName === "security") await loadSecurityView();
    } catch (err) {
      if (err.status === 401) {
        window.location.assign("/admin/login?next=/admin");
        return;
      }
      showToast(err.message, false);
    }
  }

  /* ---- Dialogs ---- */
  const productDialog = document.getElementById("productDialog");
  const productForm = document.getElementById("productForm");
  const deleteDialog = document.getElementById("confirmDeleteDialog");
  const deleteForm = document.getElementById("deleteConfirmForm");

  function openProductDialog(product = null) {
    document.getElementById("productFormFeedback").hidden = true;
    document.getElementById("productDialogTitle").textContent = product ? "Edit Sneaker" : "Add Sneaker";
    document.getElementById("prodIdInput").value = product ? String(product.id) : "";
    document.getElementById("prodVersionInput").value = product ? String(product.version) : "";
    document.getElementById("prodNameInput").value = product ? product.name : "";
    const slugEl = document.getElementById("prodSlugInput");
    slugEl.value = product ? product.slug : "";
    slugEl.disabled = Boolean(product);
    document.getElementById("prodCategoryInput").value = product ? product.category : "running";
    document.getElementById("prodCategoryLabelInput").value = product ? product.categoryLabel : "Running / Performance";
    document.getElementById("prodPriceInput").value = product ? (product.priceCents / 100).toFixed(2) : "189.00";
    document.getElementById("prodStockInput").value = product ? String(product.stockCount) : "25";
    document.getElementById("prodImageSelect").value = product ? product.imageUrl : "assets/hero_sneaker.png";
    document.getElementById("prodBadgeInput").value = product && product.badge ? product.badge : "";
    document.getElementById("prodDescInput").value = product ? product.description : "";
    productDialog.showModal();
  }

  function openDeleteDialog(product) {
    pendingDeleteProductId = product.id;
    document.getElementById("deleteDialogText").textContent =
      `Remove "${product.name}" (${product.slug})? Existing order history is preserved.`;
    document.getElementById("deleteStepUpPassword").value = "";
    document.getElementById("deleteFormFeedback").hidden = true;
    deleteDialog.showModal();
  }

  document.getElementById("newProductBtn").addEventListener("click", () => openProductDialog(null));
  document.getElementById("closeProductDialogBtn").addEventListener("click", () => productDialog.close());
  document.getElementById("cancelProductDialogBtn").addEventListener("click", () => productDialog.close());
  document.getElementById("closeDeleteDialogBtn").addEventListener("click", () => deleteDialog.close());
  document.getElementById("cancelDeleteBtn").addEventListener("click", () => deleteDialog.close());

  productForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fb = document.getElementById("productFormFeedback");
    fb.hidden = true;
    const idVal = document.getElementById("prodIdInput").value;
    const priceFloat = parseFloat(document.getElementById("prodPriceInput").value);
    const stockInt = parseInt(document.getElementById("prodStockInput").value, 10);

    const payload = {
      name: document.getElementById("prodNameInput").value.trim(),
      category: document.getElementById("prodCategoryInput").value,
      categoryLabel: document.getElementById("prodCategoryLabelInput").value.trim(),
      priceCents: Number.isFinite(priceFloat) ? Math.round(priceFloat * 100) : -1,
      stockCount: Number.isFinite(stockInt) ? stockInt : -1,
      imageUrl: document.getElementById("prodImageSelect").value,
      badge: document.getElementById("prodBadgeInput").value.trim() || null,
      description: document.getElementById("prodDescInput").value.trim(),
    };

    try {
      if (idVal) {
        payload.version = parseInt(document.getElementById("prodVersionInput").value, 10);
        await apiFetch(`/api/v1/admin/products/${idVal}`, { method: "PATCH", body: payload });
        showToast("Sneaker updated.");
      } else {
        payload.slug = document.getElementById("prodSlugInput").value.trim();
        await apiFetch("/api/v1/admin/products", { method: "POST", body: payload });
        showToast("Sneaker created.");
      }
      productDialog.close();
      await loadProducts();
    } catch (err) {
      fb.textContent = err.message;
      fb.hidden = false;
    }
  });

  deleteForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fb = document.getElementById("deleteFormFeedback");
    fb.hidden = true;
    if (!pendingDeleteProductId) return;
    try {
      await apiFetch(`/api/v1/admin/products/${pendingDeleteProductId}`, {
        method: "DELETE",
        body: { confirmPassword: document.getElementById("deleteStepUpPassword").value },
      });
      deleteDialog.close();
      showToast("Sneaker removed.");
      await loadProducts();
    } catch (err) {
      fb.textContent = err.message;
      fb.hidden = false;
    }
  });

  document.getElementById("changePasswordForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fb = document.getElementById("pwFormFeedback");
    fb.hidden = true;
    try {
      await apiFetch("/api/v1/admin/auth/change-password", {
        method: "POST",
        body: {
          currentPassword: document.getElementById("currentPasswordInput").value,
          newPassword: document.getElementById("newPasswordInput").value,
        },
      });
      window.location.assign("/admin/login");
    } catch (err) {
      fb.textContent = err.message;
      fb.hidden = false;
    }
  });

  document.getElementById("createAdminForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fb = document.getElementById("createAdminFeedback");
    fb.hidden = true;
    try {
      await apiFetch("/api/v1/admin/admins", {
        method: "POST",
        body: {
          fullName: document.getElementById("newAdminName").value.trim(),
          email: document.getElementById("newAdminEmail").value.trim(),
          role: document.getElementById("newAdminRole").value,
          password: document.getElementById("newAdminPassword").value,
          confirmPassword: document.getElementById("newAdminConfirmPass").value,
        },
      });
      e.target.reset();
      fb.textContent = "Admin operator created.";
      fb.className = "form-feedback is-success";
      fb.hidden = false;
      await loadSecurityView();
    } catch (err) {
      fb.textContent = err.message;
      fb.className = "form-feedback";
      fb.hidden = false;
    }
  });

  document.getElementById("logoutBtn").addEventListener("click", async () => {
    try {
      await apiFetch("/api/v1/admin/auth/logout", { method: "POST", body: {} });
    } finally {
      window.location.assign("/admin/login");
    }
  });

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });
  document.querySelectorAll("[data-jump-view]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.jumpView));
  });

  document.getElementById("productSearchInput").addEventListener("input", () => loadProducts());
  document.getElementById("productCategorySelect").addEventListener("change", () => loadProducts());
  document.getElementById("orderSearchInput").addEventListener("input", () => loadOrders());
  document.getElementById("orderStatusSelect").addEventListener("change", () => loadOrders());
  document.getElementById("auditActionInput").addEventListener("input", () => loadAuditLogs());

  /* ---- Bootstrap Session ---- */
  async function bootstrap() {
    try {
      const me = await apiFetch("/api/v1/admin/auth/me");
      currentAdmin = me.admin;
      csrfToken = me.csrfToken;
      document.getElementById("adminIdentityName").textContent = currentAdmin.fullName;
      document.getElementById("adminIdentityEmail").textContent = currentAdmin.email;
      document.getElementById("adminRoleBadge").textContent = currentAdmin.role;

      if (["SUPER_ADMIN", "EDITOR"].includes(currentAdmin.role)) {
        document.querySelectorAll(".editor-only").forEach((node) => {
          node.hidden = false;
        });
      }
      if (currentAdmin.role === "SUPER_ADMIN") {
        document.querySelectorAll(".super-admin-only").forEach((node) => {
          node.hidden = false;
        });
      }

      adminShell.hidden = false;
      refreshIcons();
      await switchView("overview");
    } catch (_err) {
      const next = encodeURIComponent(window.location.pathname || "/admin");
      window.location.assign(`/admin/login?next=${next}`);
    }
  }

  document.addEventListener("DOMContentLoaded", bootstrap);
})();
