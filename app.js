/* Velocity Footwear Storefront — Secure DOM Rendering & Flask API Integration */
(() => {
  "use strict";

  const SAFE_IMAGE_PREFIX = "assets/";
  const INFO_TOPICS = {
    shipping: {
      title: "Shipping & 30-Day Returns",
      body: "All Velocity orders ship free worldwide within 3 to 5 business days in 100% recycled structural boxes. Unused pairs in original condition may be returned within 30 days.",
    },
    sizing: {
      title: "US Men Sizing Guide",
      body: "Velocity sneakers fit true to US standard athletic sizing. For wide feet or thick marathon socks, select half a size up. Available sizes: US 8 through 12.",
    },
    warranty: {
      title: "2-Year Official Warranty",
      body: "Every pair is backed for 24 months against midsole delamination, carbon-plate defects, and upper seam separation under normal athletic training.",
    },
    privacy: {
      title: "Privacy Policy",
      body: "We collect only the shipping, contact, and order details required to fulfill your footwear order. Payment card digits are tokenized client-side and never persisted on our servers.",
    },
    terms: {
      title: "Terms & Conditions",
      body: "Orders are subject to real-time inventory confirmation. Promotional codes apply to eligible full-price items prior to applicable tax.",
    },
  };

  let catalogProducts = [];
  let catalogMap = new Map();
  let cart = loadSafeStorage("velocity_cart", []);
  let wishlist = loadSafeStorage("velocity_wishlist", []);
  let promoState = { code: null, discountPercent: 0, discountCents: 0, taxCents: 0, totalCents: 0 };
  let activeQuickViewSlug = null;
  let detailQty = 1;
  let activeDetailProduct = null;
  let activeTestimonialIndex = 0;

  function loadSafeStorage(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      if (!raw) return fallback;
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : fallback;
    } catch (_err) {
      return fallback;
    }
  }

  function safeImagePath(path) {
    if (typeof path === "string" && path.startsWith(SAFE_IMAGE_PREFIX) && !path.includes("..")) {
      return path;
    }
    return "assets/hero_sneaker.png";
  }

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

  async function apiRequest(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = { ...(options.headers || {}) };
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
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

  /* ================= PRELOADER & CURSOR ================= */
  window.addEventListener("load", () => {
    const preloader = document.getElementById("preloader");
    if (!preloader) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setTimeout(() => {
      preloader.style.opacity = "0";
      preloader.style.visibility = "hidden";
    }, reduced ? 50 : 350);
  });

  const cursor = document.getElementById("customCursor");
  const cursorFollower = document.getElementById("customCursorFollower");
  const canHover = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  if (cursor && cursorFollower && canHover && !reducedMotion) {
    let mouseX = 0;
    let mouseY = 0;
    let cursorX = 0;
    let cursorY = 0;
    let followerX = 0;
    let followerY = 0;

    document.addEventListener("mousemove", (e) => {
      mouseX = e.clientX;
      mouseY = e.clientY;
    });

    function animateCursor() {
      if (!document.hidden) {
        cursorX += (mouseX - cursorX) * 0.2;
        cursorY += (mouseY - cursorY) * 0.2;
        followerX += (mouseX - followerX) * 0.1;
        followerY += (mouseY - followerY) * 0.1;
        cursor.style.transform = `translate3d(${cursorX}px, ${cursorY}px, 0) translate(-50%, -50%)`;
        cursorFollower.style.transform = `translate3d(${followerX}px, ${followerY}px, 0) translate(-50%, -50%)`;
      }
      requestAnimationFrame(animateCursor);
    }
    requestAnimationFrame(animateCursor);

    document.addEventListener("mouseover", (e) => {
      if (e.target.closest("a, button, .tech-card, .tech-hotspot")) {
        document.body.classList.add("hovered-link");
      }
    });
    document.addEventListener("mouseout", (e) => {
      if (e.target.closest("a, button, .tech-card, .tech-hotspot")) {
        document.body.classList.remove("hovered-link");
      }
    });
  }

  /* ================= SCROLL PROGRESS & STICKY HEADER ================= */
  const header = document.getElementById("header");
  const scrollProgress = document.getElementById("scrollProgress");
  const backToTop = document.getElementById("backToTop");

  window.addEventListener(
    "scroll",
    () => {
      const totalScroll = document.documentElement.scrollHeight - window.innerHeight;
      const currentScroll = window.scrollY;
      if (scrollProgress && totalScroll > 0) {
        const ratio = Math.min(1, Math.max(0, currentScroll / totalScroll));
        scrollProgress.style.transform = `scaleX(${ratio})`;
      }
      if (header) header.classList.toggle("scrolled", currentScroll > 50);
      if (backToTop) backToTop.classList.toggle("show", currentScroll > 400);
    },
    { passive: true }
  );

  if (backToTop) {
    backToTop.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: reducedMotion ? "auto" : "smooth" });
    });
  }

  /* ================= MOBILE NAVIGATION DRAWER ================= */
  const mobileDrawer = document.getElementById("mobileDrawer");
  const menuToggle = document.getElementById("menuToggle");
  const mobileClose = document.getElementById("mobileClose");

  function setMobileDrawer(open) {
    if (!mobileDrawer) return;
    mobileDrawer.classList.toggle("open", open);
    mobileDrawer.setAttribute("aria-hidden", String(!open));
    if (menuToggle) menuToggle.setAttribute("aria-expanded", String(open));
  }

  if (menuToggle) menuToggle.addEventListener("click", () => setMobileDrawer(true));
  if (mobileClose) mobileClose.addEventListener("click", () => setMobileDrawer(false));
  document.querySelectorAll("[data-close-drawer]").forEach((link) => {
    link.addEventListener("click", () => setMobileDrawer(false));
  });

  /* ================= TICKER PAUSE CONTROL (WCAG 2.2.2) ================= */
  const tickerWrap = document.getElementById("tickerWrap");
  const tickerPauseBtn = document.getElementById("tickerPauseBtn");
  if (tickerWrap && tickerPauseBtn) {
    tickerPauseBtn.addEventListener("click", () => {
      const paused = tickerWrap.classList.toggle("is-paused");
      tickerPauseBtn.setAttribute("aria-pressed", String(paused));
      tickerPauseBtn.setAttribute("aria-label", paused ? "Resume scrolling guarantees" : "Pause scrolling guarantees");
    });
  }

  /* ================= CART STATE & SAFE RENDERING ================= */
  const cartCountBadge = document.getElementById("cartCount");
  const cartCountTotal = document.getElementById("cartCountTotal");
  const cartItemsList = document.getElementById("cartItemsList");
  const cartSubtotal = document.getElementById("cartSubtotal");
  const cartSidebar = document.getElementById("cartSidebar");
  const cartOverlay = document.getElementById("cartOverlay");

  function openCart() {
    if (!cartSidebar || !cartOverlay) return;
    cartSidebar.classList.add("open");
    cartOverlay.classList.add("open");
    cartSidebar.setAttribute("aria-hidden", "false");
  }

  function closeCart() {
    if (!cartSidebar || !cartOverlay) return;
    cartSidebar.classList.remove("open");
    cartOverlay.classList.remove("open");
    cartSidebar.setAttribute("aria-hidden", "true");
  }

  if (document.getElementById("cartBtn")) {
    document.getElementById("cartBtn").addEventListener("click", openCart);
  }
  if (document.getElementById("cartCloseBtn")) {
    document.getElementById("cartCloseBtn").addEventListener("click", closeCart);
  }
  if (cartOverlay) cartOverlay.addEventListener("click", closeCart);

  function addItemToCart({ slug, name, price, img, size, color = "Standard", quantity = 1 }) {
    const cleanQty = Math.max(1, Math.min(20, Number(quantity) || 1));
    const cleanSize = String(size || "US 9");
    const existing = cart.find((item) => item.slug === slug && item.size === cleanSize && item.color === color);
    if (existing) {
      existing.quantity = Math.min(20, existing.quantity + cleanQty);
    } else {
      cart.push({
        slug,
        name: String(name),
        price: Number(price),
        img: safeImagePath(img),
        size: cleanSize,
        color: String(color),
        quantity: cleanQty,
      });
    }
    renderCart();
  }

  function updateQuantity(index, delta) {
    if (!cart[index]) return;
    cart[index].quantity += delta;
    if (cart[index].quantity <= 0) {
      cart.splice(index, 1);
    }
    renderCart();
  }

  function removeFromCart(index) {
    cart.splice(index, 1);
    renderCart();
  }

  function renderCart() {
    localStorage.setItem("velocity_cart", JSON.stringify(cart));
    const totalCount = cart.reduce((acc, item) => acc + item.quantity, 0);
    if (cartCountBadge) cartCountBadge.textContent = String(totalCount);
    if (cartCountTotal) cartCountTotal.textContent = String(totalCount);

    if (cartItemsList) {
      cartItemsList.replaceChildren();
      if (cart.length === 0) {
        const empty = el("div", "cart-empty-state");
        const icon = el("i", "cart-empty-icon");
        icon.setAttribute("data-lucide", "shopping-bag");
        empty.appendChild(icon);
        empty.appendChild(el("p", "", "Your bag is currently empty."));
        const btn = el("button", "btn-primary cart-continue-btn", "Continue Shopping");
        btn.type = "button";
        btn.addEventListener("click", closeCart);
        empty.appendChild(btn);
        cartItemsList.appendChild(empty);
        if (cartSubtotal) cartSubtotal.textContent = "$0.00";
      } else {
        cart.forEach((item, idx) => {
          const card = el("div", "cart-item-card");

          const removeBtn = el("button", "cart-item-remove");
          removeBtn.type = "button";
          removeBtn.setAttribute("aria-label", `Remove ${item.name}`);
          const trashIcon = el("i", "icon-sm");
          trashIcon.setAttribute("data-lucide", "trash-2");
          removeBtn.appendChild(trashIcon);
          removeBtn.addEventListener("click", () => removeFromCart(idx));

          const imgWrap = el("div", "cart-item-img");
          const img = document.createElement("img");
          img.src = safeImagePath(item.img);
          img.alt = item.name;
          imgWrap.appendChild(img);

          const info = el("div", "cart-item-info");
          const top = el("div");
          top.appendChild(el("h4", "cart-item-title", item.name));
          top.appendChild(el("span", "cart-item-size", `Size: ${item.size}`));

          const qtyRow = el("div", "cart-item-qty-row");
          const qtySel = el("div", "qty-selector");
          const decBtn = el("button", "qty-btn", "-");
          decBtn.type = "button";
          decBtn.setAttribute("aria-label", "Decrease quantity");
          decBtn.addEventListener("click", () => updateQuantity(idx, -1));

          const qtyVal = el("span", "qty-val tabular", item.quantity);

          const incBtn = el("button", "qty-btn", "+");
          incBtn.type = "button";
          incBtn.setAttribute("aria-label", "Increase quantity");
          incBtn.addEventListener("click", () => updateQuantity(idx, 1));

          qtySel.appendChild(decBtn);
          qtySel.appendChild(qtyVal);
          qtySel.appendChild(incBtn);

          const linePrice = el("span", "cart-item-price tabular", `$${(item.price * item.quantity).toFixed(2)}`);
          qtyRow.appendChild(qtySel);
          qtyRow.appendChild(linePrice);

          info.appendChild(top);
          info.appendChild(qtyRow);

          card.appendChild(removeBtn);
          card.appendChild(imgWrap);
          card.appendChild(info);
          cartItemsList.appendChild(card);
        });

        const subtotal = cart.reduce((acc, item) => acc + item.price * item.quantity, 0);
        if (cartSubtotal) cartSubtotal.textContent = `$${subtotal.toFixed(2)}`;
      }
      refreshIcons();
    }

    if (document.getElementById("checkoutSummaryItems")) {
      initCheckoutPage();
    }
  }

  /* ================= WISHLIST ================= */
  function syncWishlistUI() {
    localStorage.setItem("velocity_wishlist", JSON.stringify(wishlist));
    const badge = document.getElementById("wishlistCount");
    if (badge) {
      badge.textContent = String(wishlist.length);
      badge.classList.toggle("is-hidden", wishlist.length === 0);
    }
    document.querySelectorAll("[data-wishlist-slug]").forEach((btn) => {
      const slug = btn.dataset.wishlistSlug;
      const saved = wishlist.includes(slug);
      btn.classList.toggle("active", saved);
      btn.setAttribute("aria-pressed", String(saved));
    });
    const detailWishBtn = document.getElementById("detailWishlistBtn");
    if (detailWishBtn && activeDetailProduct) {
      const saved = wishlist.includes(activeDetailProduct.slug);
      detailWishBtn.classList.toggle("active", saved);
      detailWishBtn.setAttribute("aria-pressed", String(saved));
    }
  }

  function toggleWishlistSlug(slug) {
    if (!slug) return;
    if (wishlist.includes(slug)) {
      wishlist = wishlist.filter((s) => s !== slug);
    } else {
      wishlist.push(slug);
    }
    syncWishlistUI();
    renderWishlistModal();
  }

  function renderWishlistModal() {
    const body = document.getElementById("wishlistModalBody");
    if (!body) return;
    body.replaceChildren();
    if (wishlist.length === 0) {
      body.appendChild(el("p", "utility-empty", "No saved footwear yet. Tap the heart icon on any sneaker to save it."));
      return;
    }
    wishlist.forEach((slug) => {
      const p = catalogMap.get(slug) || {
        slug,
        name: slug.replace(/-/g, " "),
        priceFormatted: "$189.00",
        priceCents: 18900,
        imageUrl: "assets/hero_sneaker.png",
      };
      const row = el("div", "utility-result-item");
      const img = document.createElement("img");
      img.src = safeImagePath(p.imageUrl);
      img.alt = p.name;
      const meta = el("div", "utility-result-meta");
      const link = el("a", "utility-result-title", p.name);
      link.href = `product.html?slug=${encodeURIComponent(p.slug)}`;
      meta.appendChild(link);
      meta.appendChild(el("span", "tabular", p.priceFormatted));
      const addBtn = el("button", "btn-primary btn-compact", "Add");
      addBtn.type = "button";
      addBtn.addEventListener("click", () => {
        addItemToCart({ slug: p.slug, name: p.name, price: p.priceCents / 100, img: p.imageUrl, size: "US 9" });
        closeAllModals();
        openCart();
      });
      row.appendChild(img);
      row.appendChild(meta);
      row.appendChild(addBtn);
      body.appendChild(row);
    });
  }

  /* ================= MODALS & UTILITY DRAWERS ================= */
  function openModal(modalId) {
    const modal = document.getElementById(modalId);
    if (!modal) return;
    modal.classList.add("open");
    modal.setAttribute("aria-hidden", "false");
    setMobileDrawer(false);
  }

  function closeAllModals() {
    document.querySelectorAll(".quickview-modal.open, .utility-modal.open").forEach((m) => {
      m.classList.remove("open");
      m.setAttribute("aria-hidden", "true");
    });
  }

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeAllModals();
      closeCart();
      setMobileDrawer(false);
    }
  });

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeAllModals());
  });
  document.querySelectorAll(".utility-modal, .quickview-modal").forEach((overlay) => {
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) closeAllModals();
    });
  });

  if (document.getElementById("searchOpenBtn")) {
    document.getElementById("searchOpenBtn").addEventListener("click", () => {
      openModal("searchModal");
      renderSearchResults("");
      const inp = document.getElementById("catalogSearchInput");
      if (inp) inp.focus();
    });
  }
  if (document.getElementById("wishlistOpenBtn")) {
    document.getElementById("wishlistOpenBtn").addEventListener("click", () => {
      renderWishlistModal();
      openModal("wishlistModal");
    });
  }
  if (document.getElementById("accountOpenBtn")) {
    document.getElementById("accountOpenBtn").addEventListener("click", () => openModal("accountModal"));
  }
  if (document.getElementById("openPreorderBtn")) {
    document.getElementById("openPreorderBtn").addEventListener("click", () => openModal("preorderModal"));
  }
  document.querySelectorAll("[data-open-modal]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.dataset.openModal;
      if (id === "wishlistModal") renderWishlistModal();
      openModal(id);
    });
  });

  document.querySelectorAll("[data-info-topic]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const info = INFO_TOPICS[btn.dataset.infoTopic];
      if (!info) return;
      document.getElementById("infoModalTitle").textContent = info.title;
      document.getElementById("infoModalBody").textContent = info.body;
      openModal("infoModal");
    });
  });

  document.querySelectorAll("[data-utility-tab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      const target = tab.dataset.utilityTab;
      document.querySelectorAll("[data-utility-tab]").forEach((t) => t.classList.toggle("active", t === tab));
      document.getElementById("tab-track").hidden = target !== "track";
      document.getElementById("tab-support").hidden = target !== "support";
    });
  });

  /* ================= CATALOG HYDRATION & SEARCH ================= */
  async function loadCatalog() {
    try {
      const data = await apiRequest("/api/v1/products");
      catalogProducts = data.items || [];
      catalogMap = new Map(catalogProducts.map((p) => [p.slug, p]));
      hydrateStaticCards();
      if (document.body.classList.contains("product-page")) {
        hydrateProductDetailPage();
      }
    } catch (_err) {
      // Fallback gracefully if viewed as static file without Flask running
      const fallbackList = [
        { slug: "aero-swift-pro", name: "Aero Swift Pro", category: "running", categoryLabel: "Running / Performance", priceCents: 18900, priceFormatted: "$189.00", imageUrl: "assets/sneaker_2.png", description: "Engineered with responsive aero-mesh and dynamic shock-absorbing heels." },
        { slug: "pulse-x-trainer", name: "Pulse X Trainer", category: "training", categoryLabel: "Gym / CrossFit", priceCents: 15900, priceFormatted: "$159.00", imageUrl: "assets/sneaker_1.png", description: "Features ultra-grip soles and a wide platform foundation for stability." },
        { slug: "urban-grid-jogger", name: "Urban Grid Jogger", category: "lifestyle", categoryLabel: "Lifestyle / Streetwear", priceCents: 14500, priceFormatted: "$145.00", imageUrl: "assets/hero_sneaker.png", description: "A hybrid sneaker combining suede overlays with responsive cushioning." },
        { slug: "v-apex-01", name: "V-Apex 01", category: "running", categoryLabel: "Road Run", priceCents: 21000, priceFormatted: "$210.00", imageUrl: "assets/sneaker_1.png", description: "Carbon fiber-plated speed shoe built for road race dominance." },
        { slug: "volt-cloud-cruiser", name: "Volt Cloud-Cruiser", category: "running", categoryLabel: "Recovery / Jogging", priceCents: 17500, priceFormatted: "$175.00", imageUrl: "assets/sneaker_2.png", description: "Maximum cushion recovery trainer for daily jogging." },
        { slug: "phantom-trail", name: "Phantom Trail", category: "running", categoryLabel: "Trail Running", priceCents: 19500, priceFormatted: "$195.00", imageUrl: "assets/hero_sneaker.png", description: "Water-repellent trail specialist featuring multi-depth V-Grip lugs." },
        { slug: "velocity-v-max-fusion", name: "Velocity V-Max Fusion", category: "limited", categoryLabel: "Limited Edition Release", priceCents: 24500, priceFormatted: "$245.00", imageUrl: "assets/hero_sneaker.png", description: "Monofilament mesh with supercritical bio-foam and dual carbon plates." },
      ];
      catalogProducts = fallbackList;
      catalogMap = new Map(fallbackList.map((p) => [p.slug, p]));
    }
    syncWishlistUI();
  }

  function hydrateStaticCards() {
    document.querySelectorAll(".product-card[data-slug]").forEach((card) => {
      const p = catalogMap.get(card.dataset.slug);
      if (!p) return;
      const titleEl = card.querySelector(".product-title");
      const priceEl = card.querySelector(".product-price");
      const catEl = card.querySelector(".product-category");
      if (titleEl) titleEl.textContent = p.name;
      if (priceEl) priceEl.textContent = p.priceFormatted;
      if (catEl) catEl.textContent = p.categoryLabel;
    });
  }

  function renderSearchResults(query) {
    const wrap = document.getElementById("catalogSearchResults");
    if (!wrap) return;
    const q = query.trim().toLowerCase();
    const matches = catalogProducts.filter(
      (p) => !q || p.name.toLowerCase().includes(q) || p.categoryLabel.toLowerCase().includes(q)
    );
    wrap.replaceChildren();
    if (matches.length === 0) {
      wrap.appendChild(el("p", "utility-empty", "No footwear matched your search."));
      return;
    }
    matches.slice(0, 8).forEach((p) => {
      const row = el("div", "utility-result-item");
      const img = document.createElement("img");
      img.src = safeImagePath(p.imageUrl);
      img.alt = p.name;
      const meta = el("div", "utility-result-meta");
      const link = el("a", "utility-result-title", p.name);
      link.href = `product.html?slug=${encodeURIComponent(p.slug)}`;
      meta.appendChild(link);
      meta.appendChild(el("span", "tabular", `${p.categoryLabel} · ${p.priceFormatted}`));
      const addBtn = el("button", "btn-primary btn-compact", "Add");
      addBtn.type = "button";
      addBtn.addEventListener("click", () => {
        addItemToCart({ slug: p.slug, name: p.name, price: p.priceCents / 100, img: p.imageUrl, size: "US 9" });
        closeAllModals();
        openCart();
      });
      row.appendChild(img);
      row.appendChild(meta);
      row.appendChild(addBtn);
      wrap.appendChild(row);
    });
  }

  const searchInput = document.getElementById("catalogSearchInput");
  if (searchInput) {
    searchInput.addEventListener("input", () => renderSearchResults(searchInput.value));
  }

  /* ================= PRODUCT CARD INTERACTIONS & QUICK VIEW ================= */
  function openQuickViewBySlug(slug) {
    const p = catalogMap.get(slug);
    if (!p) return;
    activeQuickViewSlug = p.slug;
    document.getElementById("quickViewTitle").textContent = p.name;
    document.getElementById("quickViewPrice").textContent = p.priceFormatted;
    document.getElementById("quickViewImg").src = safeImagePath(p.imageUrl);
    document.getElementById("quickViewImg").alt = p.name;
    document.getElementById("quickViewDesc").textContent = p.description;
    document.getElementById("quickViewDetailLink").href = `product.html?slug=${encodeURIComponent(p.slug)}`;
    openModal("quickViewModal");
  }

  document.addEventListener("click", (e) => {
    const wishBtn = e.target.closest("[data-wishlist-slug]");
    if (wishBtn) {
      toggleWishlistSlug(wishBtn.dataset.wishlistSlug);
      return;
    }

    const qvBtn = e.target.closest("[data-quickview-slug]");
    if (qvBtn) {
      openQuickViewBySlug(qvBtn.dataset.quickviewSlug);
      return;
    }

    const addBtn = e.target.closest("[data-add-slug]");
    if (addBtn) {
      const slug = addBtn.dataset.addSlug;
      const p = catalogMap.get(slug);
      if (p) {
        addItemToCart({ slug: p.slug, name: p.name, price: p.priceCents / 100, img: p.imageUrl, size: "US 9" });
      } else {
        const card = addBtn.closest(".product-card");
        const name = card?.querySelector(".product-title")?.textContent.trim() || "Velocity Sneaker";
        const priceText = card?.querySelector(".product-price")?.textContent.trim() || "$189.00";
        const img = card?.querySelector("img")?.getAttribute("src") || "assets/hero_sneaker.png";
        addItemToCart({ slug, name, price: parseFloat(priceText.replace("$", "")) || 189, img, size: "US 9" });
      }
      openCart();
    }
  });

  if (document.getElementById("quickViewCloseBtn")) {
    document.getElementById("quickViewCloseBtn").addEventListener("click", closeAllModals);
  }
  document.querySelectorAll("[data-qv-size]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-qv-size]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
    });
  });
  if (document.getElementById("quickViewAddBtn")) {
    document.getElementById("quickViewAddBtn").addEventListener("click", () => {
      const p = catalogMap.get(activeQuickViewSlug);
      if (!p) return;
      const sizeBtn = document.querySelector("[data-qv-size].active");
      const size = "US " + (sizeBtn ? sizeBtn.dataset.qvSize : "9");
      addItemToCart({ slug: p.slug, name: p.name, price: p.priceCents / 100, img: p.imageUrl, size });
      closeAllModals();
      openCart();
    });
  }

  /* ================= CATEGORY FILTERING & SPORT CARDS ================= */
  function applyCategoryFilter(category) {
    document.querySelectorAll(".filter-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.filter === category);
    });
    document.querySelectorAll("#productGrid .product-card").forEach((card) => {
      const match = category === "all" || card.dataset.category === category;
      card.style.display = match ? "flex" : "none";
    });
  }

  document.querySelectorAll(".filter-btn").forEach((btn) => {
    btn.addEventListener("click", () => applyCategoryFilter(btn.dataset.filter));
  });
  document.querySelectorAll("[data-sport-filter]").forEach((link) => {
    link.addEventListener("click", () => applyCategoryFilter(link.dataset.sportFilter));
  });

  /* ================= TECH HOTSPOTS & SLIDERS ================= */
  const techImages = ["assets/hero_sneaker.png", "assets/sneaker_1.png", "assets/sneaker_2.png"];
  function activateTechCard(index) {
    document.querySelectorAll(".tech-card").forEach((card) => {
      card.classList.toggle("active", Number(card.dataset.techIndex) === index);
    });
    const shoeImg = document.getElementById("techShoeImg");
    if (shoeImg && techImages[index]) {
      shoeImg.src = techImages[index];
    }
  }
  document.querySelectorAll("[data-tech-index]").forEach((node) => {
    node.addEventListener("click", () => activateTechCard(Number(node.dataset.techIndex)));
  });

  const slider = document.getElementById("sliderContainer");
  if (slider && document.getElementById("slidePrev") && document.getElementById("slideNext")) {
    document.getElementById("slidePrev").addEventListener("click", () => slider.scrollBy({ left: -350, behavior: "smooth" }));
    document.getElementById("slideNext").addEventListener("click", () => slider.scrollBy({ left: 350, behavior: "smooth" }));
  }

  const testimonialCards = document.querySelectorAll(".testimonial-card");
  const testimonialDots = document.querySelectorAll(".testimonial-dot");
  function setTestimonial(idx) {
    activeTestimonialIndex = idx;
    testimonialCards.forEach((c, i) => c.classList.toggle("active", i === idx));
    testimonialDots.forEach((d, i) => d.classList.toggle("active", i === idx));
  }
  testimonialDots.forEach((dot) => {
    dot.addEventListener("click", () => setTestimonial(Number(dot.dataset.testimonialIndex)));
  });

  /* ================= LIMITED EDITION COUNTDOWN ================= */
  const countdownDate = new Date();
  countdownDate.setDate(countdownDate.getDate() + 7);
  function updateCountdown() {
    const daysEl = document.getElementById("days");
    const hoursEl = document.getElementById("hours");
    const minutesEl = document.getElementById("minutes");
    const secondsEl = document.getElementById("seconds");
    if (!daysEl || !hoursEl || !minutesEl || !secondsEl) return;
    const distance = Math.max(0, countdownDate.getTime() - Date.now());
    daysEl.textContent = String(Math.floor(distance / (1000 * 60 * 60 * 24))).padStart(2, "0");
    hoursEl.textContent = String(Math.floor((distance / (1000 * 60 * 60)) % 24)).padStart(2, "0");
    minutesEl.textContent = String(Math.floor((distance / (1000 * 60)) % 60)).padStart(2, "0");
    secondsEl.textContent = String(Math.floor((distance / 1000) % 60)).padStart(2, "0");
  }
  if (document.getElementById("days")) {
    updateCountdown();
    setInterval(updateCountdown, 1000);
  }

  /* ================= PRODUCT DETAIL PAGE ================= */
  function hydrateProductDetailPage() {
    const params = new URLSearchParams(window.location.search);
    const slug = params.get("slug") || "velocity-v-max-fusion";
    const p = catalogMap.get(slug) || catalogMap.get("velocity-v-max-fusion");
    if (!p) return;
    activeDetailProduct = p;

    document.title = `Velocity™ | ${p.name}`;
    document.getElementById("detailBreadcrumbCat").textContent = p.categoryLabel;
    document.getElementById("detailBreadcrumbName").textContent = p.name;
    document.getElementById("detailProductBadge").textContent = p.badge || p.categoryLabel;
    document.getElementById("detailProductTitle").textContent = p.name;
    document.getElementById("detailProductPrice").textContent = p.priceFormatted;
    document.getElementById("detailProductDesc").textContent = p.description;
    document.getElementById("detailStockLabel").textContent =
      p.stockCount > 0 ? `In Stock (${p.stockCount} pairs available)` : "Out of Stock";

    const mainImg = document.getElementById("mainDisplayImg");
    if (mainImg) {
      mainImg.src = safeImagePath(p.imageUrl);
      mainImg.alt = p.name;
    }

    if (p.specs) {
      const specsEl = document.getElementById("detailSpecsText");
      if (specsEl) {
        specsEl.textContent = `Weight: ${p.weightGrams || 200} grams. Drop: ${p.specs.drop || "8mm"}. Upper: ${p.specs.upper || "Cyber-Knit"}. Midsole: ${p.specs.midsole || "Bio-Foam"}.`;
      }
    }
    syncWishlistUI();
  }

  if (document.body.classList.contains("product-page")) {
    document.querySelectorAll("[data-thumb-btn]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-thumb-btn]").forEach((t) => t.classList.remove("active"));
        btn.classList.add("active");
        const img = btn.querySelector("img");
        const mainDisplay = document.getElementById("mainDisplayImg");
        if (img && mainDisplay) mainDisplay.src = safeImagePath(img.getAttribute("src"));
      });
    });

    document.querySelectorAll(".color-swatch-btn").forEach((swatch) => {
      swatch.addEventListener("click", () => {
        document.querySelectorAll(".color-swatch-btn").forEach((s) => s.classList.remove("active"));
        swatch.classList.add("active");
        document.getElementById("activeColorName").textContent = swatch.dataset.colorName;
        document.body.className = "product-page theme-" + swatch.dataset.colorTheme;
        document.getElementById("mainDisplayImg").src = safeImagePath(swatch.dataset.mainAsset);
      });
    });

    document.querySelectorAll("[data-detail-size]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-detail-size]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
      });
    });

    document.getElementById("detailQtyDec")?.addEventListener("click", () => {
      detailQty = Math.max(1, detailQty - 1);
      document.getElementById("detailQtyValue").textContent = String(detailQty);
    });
    document.getElementById("detailQtyInc")?.addEventListener("click", () => {
      detailQty = Math.min(20, detailQty + 1);
      document.getElementById("detailQtyValue").textContent = String(detailQty);
    });

    document.getElementById("detailAddToCartBtn")?.addEventListener("click", () => {
      const p = activeDetailProduct || {
        slug: "velocity-v-max-fusion",
        name: document.getElementById("detailProductTitle").textContent.trim(),
        priceCents: 24500,
        imageUrl: document.getElementById("mainDisplayImg").getAttribute("src"),
      };
      const sizeBtn = document.querySelector("[data-detail-size].active");
      const size = "US " + (sizeBtn ? sizeBtn.dataset.detailSize : "9");
      const color = document.getElementById("activeColorName")?.textContent.trim() || "Standard";
      addItemToCart({
        slug: p.slug,
        name: p.name,
        price: p.priceCents / 100,
        img: p.imageUrl,
        size,
        color,
        quantity: detailQty,
      });
      openCart();
    });

    document.getElementById("detailWishlistBtn")?.addEventListener("click", () => {
      toggleWishlistSlug(activeDetailProduct ? activeDetailProduct.slug : "velocity-v-max-fusion");
    });

    document.querySelectorAll(".accordion-trigger").forEach((trigger) => {
      trigger.addEventListener("click", () => {
        const isOpen = trigger.classList.contains("active");
        document.querySelectorAll(".accordion-trigger").forEach((t) => {
          t.classList.remove("active");
          t.setAttribute("aria-expanded", "false");
          t.nextElementSibling?.classList.remove("open");
        });
        if (!isOpen) {
          trigger.classList.add("active");
          trigger.setAttribute("aria-expanded", "true");
          trigger.nextElementSibling?.classList.add("open");
        }
      });
    });
  }

  /* ================= PUBLIC FORMS (NEWSLETTER, PREORDER, TRACK, SUPPORT) ================= */
  const newsletterForm = document.getElementById("newsletterForm");
  if (newsletterForm) {
    newsletterForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = document.getElementById("newsletterSubmitBtn");
      const fb = document.getElementById("newsletterFeedback");
      const email = document.getElementById("newsletterEmail").value.trim();
      const company = document.getElementById("newsletterCompany").value;
      fb.hidden = true;
      if (btn.getAttribute("aria-disabled") === "true") return;

      btn.setAttribute("aria-disabled", "true");
      try {
        await apiRequest("/api/v1/newsletter", { method: "POST", body: { email, company } });
        fb.textContent = `Subscribed ${email}. Watch your inbox for V-Max drop alerts.`;
        fb.className = "inline-form-status is-success";
        fb.hidden = false;
        newsletterForm.reset();
      } catch (err) {
        fb.textContent = err.message || "Unable to subscribe right now.";
        fb.className = "inline-form-status is-error";
        fb.hidden = false;
      } finally {
        btn.removeAttribute("aria-disabled");
      }
    });
  }

  const preorderForm = document.getElementById("preorderForm");
  if (preorderForm) {
    preorderForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fb = document.getElementById("preorderFeedback");
      fb.hidden = true;
      try {
        const data = await apiRequest("/api/v1/preorders", {
          method: "POST",
          body: {
            fullName: document.getElementById("preorderName").value.trim(),
            email: document.getElementById("preorderEmail").value.trim(),
            shoeSize: document.getElementById("preorderSize").value,
            productSlug: "velocity-v-max-fusion",
            company: document.getElementById("preorderCompany").value,
          },
        });
        fb.textContent = `Reservation confirmed (${data.preorder.preorderRef}) for size US ${data.preorder.shoeSize}.`;
        fb.className = "utility-feedback is-success";
        fb.hidden = false;
        preorderForm.reset();
      } catch (err) {
        fb.textContent = err.message;
        fb.className = "utility-feedback is-error";
        fb.hidden = false;
      }
    });
  }

  const trackForm = document.getElementById("trackOrderForm");
  if (trackForm) {
    trackForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fb = document.getElementById("trackOrderResult");
      fb.hidden = true;
      try {
        const data = await apiRequest("/api/v1/orders/track", {
          method: "POST",
          body: {
            orderRef: document.getElementById("trackOrderRef").value.trim(),
            email: document.getElementById("trackOrderEmail").value.trim(),
          },
        });
        const o = data.order;
        fb.textContent = `Order ${o.orderRef}: status is ${o.status.toUpperCase()} (${o.totalFormatted}, ${o.items.length} line item(s)).`;
        fb.className = "utility-feedback is-success";
        fb.hidden = false;
      } catch (err) {
        fb.textContent = err.message;
        fb.className = "utility-feedback is-error";
        fb.hidden = false;
      }
    });
  }

  const supportForm = document.getElementById("supportInquiryForm");
  if (supportForm) {
    supportForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fb = document.getElementById("supportFeedback");
      fb.hidden = true;
      try {
        const data = await apiRequest("/api/v1/contact", {
          method: "POST",
          body: {
            name: document.getElementById("supportName").value.trim(),
            email: document.getElementById("supportEmail").value.trim(),
            topic: document.getElementById("supportTopic").value,
            message: document.getElementById("supportMessage").value.trim(),
            company: document.getElementById("supportCompany").value,
          },
        });
        fb.textContent = `Inquiry received (${data.inquiry.inquiryRef}). Our team will follow up via email.`;
        fb.className = "utility-feedback is-success";
        fb.hidden = false;
        supportForm.reset();
      } catch (err) {
        fb.textContent = err.message;
        fb.className = "utility-feedback is-error";
        fb.hidden = false;
      }
    });
  }

  /* ================= CHECKOUT PAGE ================= */
  function initCheckoutPage() {
    const summaryList = document.getElementById("checkoutSummaryItems");
    if (!summaryList) return;

    summaryList.replaceChildren();
    if (cart.length === 0) {
      summaryList.appendChild(el("p", "checkout-empty-note", "Your bag is currently empty."));
      updateCheckoutTotals(0);
      return;
    }

    cart.forEach((item) => {
      const row = el("div", "checkout-summary-item");
      const imgWrap = el("div", "summary-item-img");
      const img = document.createElement("img");
      img.src = safeImagePath(item.img);
      img.alt = item.name;
      imgWrap.appendChild(img);

      const info = el("div", "summary-item-info");
      info.appendChild(el("h3", "summary-item-title", item.name));
      info.appendChild(el("div", "summary-item-meta", `Size: ${item.size} | Qty: ${item.quantity}`));

      const price = el("span", "summary-item-price tabular", `$${(item.price * item.quantity).toFixed(2)}`);
      row.appendChild(imgWrap);
      row.appendChild(info);
      row.appendChild(price);
      summaryList.appendChild(row);
    });

    const subtotalCents = cart.reduce((acc, item) => acc + Math.round(item.price * 100) * item.quantity, 0);
    updateCheckoutTotals(subtotalCents);
  }

  function updateCheckoutTotals(subtotalCents) {
    const summarySubtotal = document.getElementById("summarySubtotal");
    const summaryTax = document.getElementById("summaryTax");
    const summaryTotal = document.getElementById("summaryTotal");
    const promoRow = document.getElementById("promoRow");
    const summaryDiscount = document.getElementById("summaryDiscount");
    const promoPct = document.getElementById("promoPercentLabel");
    if (!summarySubtotal || !summaryTax || !summaryTotal) return;

    const discountCents = promoState.code
      ? Math.round(subtotalCents * (promoState.discountPercent / 100))
      : 0;
    const taxableCents = Math.max(0, subtotalCents - discountCents);
    const taxCents = Math.round(taxableCents * 0.08);
    const totalCents = taxableCents + taxCents;

    summarySubtotal.textContent = `$${(subtotalCents / 100).toFixed(2)}`;
    if (promoRow && summaryDiscount) {
      if (promoState.code && subtotalCents > 0) {
        promoRow.hidden = false;
        if (promoPct) promoPct.textContent = String(promoState.discountPercent);
        summaryDiscount.textContent = `-$${(discountCents / 100).toFixed(2)}`;
      } else {
        promoRow.hidden = true;
      }
    }
    summaryTax.textContent = `$${(taxCents / 100).toFixed(2)}`;
    summaryTotal.textContent = `$${(totalCents / 100).toFixed(2)}`;
  }

  const cardNumInput = document.getElementById("cardNumInput");
  const cardNameInput = document.getElementById("cardNameInput");
  const cardExpiryInput = document.getElementById("cardExpiryInput");
  const cardCvvInput = document.getElementById("cardCvvInput");
  const creditCard3D = document.getElementById("creditCard3D");

  if (cardNumInput) {
    cardNumInput.addEventListener("input", () => {
      const clean = cardNumInput.value.replace(/\D/g, "").slice(0, 16);
      const formatted = clean.replace(/(.{4})/g, "$1 ").trim();
      cardNumInput.value = formatted;
      document.getElementById("cardNumDisplay").textContent = formatted || "•••• •••• •••• ••••";
    });
  }
  if (cardNameInput) {
    cardNameInput.addEventListener("input", () => {
      document.getElementById("cardHolderDisplay").textContent =
        cardNameInput.value.trim().toUpperCase() || "YOUR FULL NAME";
    });
  }
  if (cardExpiryInput) {
    cardExpiryInput.addEventListener("input", () => {
      const clean = cardExpiryInput.value.replace(/\D/g, "").slice(0, 4);
      const formatted = clean.length > 2 ? `${clean.slice(0, 2)}/${clean.slice(2)}` : clean;
      cardExpiryInput.value = formatted;
      document.getElementById("cardExpiryDisplay").textContent = formatted || "MM/YY";
    });
  }
  if (cardCvvInput) {
    cardCvvInput.addEventListener("input", () => {
      const clean = cardCvvInput.value.replace(/\D/g, "").slice(0, 4);
      cardCvvInput.value = clean;
      document.getElementById("cardCvvDisplay").textContent = clean ? "•".repeat(clean.length) : "•••";
    });
    cardCvvInput.addEventListener("focus", () => creditCard3D?.classList.add("flipped"));
    cardCvvInput.addEventListener("blur", () => creditCard3D?.classList.remove("flipped"));
  }

  const applyPromoBtn = document.getElementById("applyPromoBtn");
  if (applyPromoBtn) {
    applyPromoBtn.addEventListener("click", async () => {
      const input = document.getElementById("promoInput");
      const feedback = document.getElementById("promoFeedback");
      const subtotalCents = cart.reduce((acc, item) => acc + Math.round(item.price * 100) * item.quantity, 0);
      try {
        const data = await apiRequest("/api/v1/promo/validate", {
          method: "POST",
          body: { promoCode: input.value.trim(), subtotalCents },
        });
        promoState = {
          code: data.promo.code,
          discountPercent: data.promo.discountPercent,
          discountCents: data.promo.discountCents,
          taxCents: data.promo.taxCents,
          totalCents: data.promo.totalCents,
        };
        feedback.className = "promo-feedback success";
        feedback.textContent = `Promo applied: ${promoState.discountPercent}% discount verified.`;
        updateCheckoutTotals(subtotalCents);
      } catch (err) {
        promoState = { code: null, discountPercent: 0, discountCents: 0, taxCents: 0, totalCents: 0 };
        feedback.className = "promo-feedback error";
        feedback.textContent = err.message || "Invalid promo coupon.";
        updateCheckoutTotals(subtotalCents);
      }
    });
  }

  function detectCardBrand(digits) {
    if (digits.startsWith("4")) return "Visa";
    if (/^5[1-5]/.test(digits)) return "Mastercard";
    if (/^3[47]/.test(digits)) return "Amex";
    return "DemoCard";
  }

  function clearCheckoutErrors() {
    const summary = document.getElementById("checkoutErrorSummary");
    if (summary) {
      summary.hidden = true;
      summary.textContent = "";
    }
    document.querySelectorAll(".checkout-field-error").forEach((p) => {
      p.hidden = true;
      p.textContent = "";
    });
    document.querySelectorAll("#checkoutForm input").forEach((inp) => inp.removeAttribute("aria-invalid"));
  }

  function showCheckoutFieldError(fieldName, message) {
    const errEl = document.getElementById("err-" + fieldName);
    const input = document.querySelector(`#checkoutForm [name="${fieldName}"]`);
    if (input) input.setAttribute("aria-invalid", "true");
    if (errEl) {
      errEl.textContent = message;
      errEl.hidden = false;
    }
  }

  const checkoutForm = document.getElementById("checkoutForm");
  if (checkoutForm) {
    let checkoutAttemptKey = crypto.randomUUID ? crypto.randomUUID() : `idem-${Date.now()}`;

    checkoutForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submitBtn = document.getElementById("checkoutSubmitBtn");
      const statusLive = document.getElementById("checkoutStatusLive");
      if (submitBtn.getAttribute("aria-disabled") === "true") return;

      clearCheckoutErrors();
      if (cart.length === 0) {
        const summary = document.getElementById("checkoutErrorSummary");
        summary.textContent = "Your shopping bag is empty. Add footwear before checking out.";
        summary.hidden = false;
        return;
      }

      const cardDigits = (cardNumInput?.value || "").replace(/\D/g, "");
      const expiryVal = (cardExpiryInput?.value || "").trim();
      const cvvVal = (cardCvvInput?.value || "").trim();
      const cardHolderVal = (cardNameInput?.value || "").trim();

      let localBad = false;
      if (cardHolderVal.length < 2) {
        showCheckoutFieldError("cardHolder", "Enter the cardholder name.");
        localBad = true;
      }
      if (cardDigits.length < 13 || cardDigits.length > 19) {
        showCheckoutFieldError("cardNumber", "Enter a 13 to 19 digit card number.");
        localBad = true;
      }
      if (!/^(0[1-9]|1[0-2])\/\d{2}$/.test(expiryVal)) {
        showCheckoutFieldError("cardExpiry", "Use MM/YY format.");
        localBad = true;
      }
      if (!/^\d{3,4}$/.test(cvvVal)) {
        showCheckoutFieldError("cardCvv", "Enter 3 or 4 digits.");
        localBad = true;
      }
      if (localBad) {
        document.querySelector('#checkoutForm [aria-invalid="true"]')?.focus();
        return;
      }

      // Client-side tokenization: raw card PAN and CVV never leave the browser
      const cardBrand = detectCardBrand(cardDigits);
      const cardLast4 = cardDigits.slice(-4);
      const tokenSuffix = crypto.randomUUID ? crypto.randomUUID().replace(/-/g, "") : String(Date.now());
      const paymentToken = `tok_demo_${cardLast4}_${tokenSuffix}`;

      submitBtn.setAttribute("aria-disabled", "true");
      if (statusLive) statusLive.textContent = "Submitting order...";

      try {
        const res = await apiRequest("/api/v1/orders", {
          method: "POST",
          headers: { "Idempotency-Key": checkoutAttemptKey },
          body: {
            customerName: document.getElementById("shipName").value.trim(),
            customerEmail: document.getElementById("shipEmail").value.trim(),
            customerPhone: document.getElementById("shipPhone").value.trim(),
            shippingAddress: document.getElementById("shipAddress").value.trim(),
            shippingCity: document.getElementById("shipCity").value.trim(),
            shippingState: document.getElementById("shipState").value.trim(),
            shippingZip: document.getElementById("shipZip").value.trim(),
            promoCode: promoState.code,
            cardBrand,
            cardLast4,
            paymentToken,
            company: document.getElementById("checkoutCompany").value,
            items: cart.map((item) => ({
              slug: item.slug || item.name,
              size: item.size,
              color: item.color || "Standard",
              quantity: item.quantity,
            })),
          },
        });

        const order = res.order;
        document.getElementById("receiptOrderId").textContent = "#" + order.orderRef;
        document.getElementById("receiptAmount").textContent = order.totalFormatted;
        document.getElementById("receiptCardMeta").textContent = `${order.cardBrand} •••• ${order.cardLast4}`;
        document.getElementById("stepCompleteLine")?.classList.add("active");
        document.getElementById("stepCompleteItem")?.classList.add("active");

        const modal = document.getElementById("orderSuccessModal");
        modal.classList.add("open");
        modal.setAttribute("aria-hidden", "false");
        checkoutAttemptKey = crypto.randomUUID ? crypto.randomUUID() : `idem-${Date.now()}`;
      } catch (err) {
        const summary = document.getElementById("checkoutErrorSummary");
        summary.textContent = err.message || "Unable to complete checkout.";
        summary.hidden = false;
        if (err.payload?.errors) {
          Object.entries(err.payload.errors).forEach(([field, msgs]) => {
            if (Array.isArray(msgs) && msgs.length) showCheckoutFieldError(field, msgs[0]);
          });
        }
        document.querySelector('#checkoutForm [aria-invalid="true"]')?.focus();
      } finally {
        submitBtn.removeAttribute("aria-disabled");
        if (statusLive) statusLive.textContent = "";
      }
    });

    document.getElementById("closeSuccessModalBtn")?.addEventListener("click", () => {
      cart = [];
      promoState = { code: null, discountPercent: 0, discountCents: 0, taxCents: 0, totalCents: 0 };
      renderCart();
      window.location.assign("index.html#arrivals");
    });
  }

  /* ================= BOOTSTRAP ================= */
  document.addEventListener("DOMContentLoaded", () => {
    refreshIcons();
    renderCart();
    loadCatalog();
  });
})();
