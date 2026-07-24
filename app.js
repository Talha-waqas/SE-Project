// Initialize Lucide Icons
lucide.createIcons();

// --- PRELOADER HIDE ---
window.addEventListener('load', () => {
  const preloader = document.getElementById('preloader');
  setTimeout(() => {
    preloader.style.opacity = '0';
    preloader.style.visibility = 'hidden';
  }, 1000); // 1 second loader simulation for high-end aesthetic
});

// --- CUSTOM CURSOR TRACKER (with Lerp for smooth delay) ---
const cursor = document.getElementById('customCursor');
const cursorFollower = document.getElementById('customCursorFollower');

let mouseX = 0, mouseY = 0;
let cursorX = 0, cursorY = 0;
let followerX = 0, followerY = 0;

document.addEventListener('mousemove', (e) => {
  mouseX = e.clientX;
  mouseY = e.clientY;
});

function animateCursor() {
  // Lerp calculations for smooth trailing effect
  cursorX += (mouseX - cursorX) * 0.2;
  cursorY += (mouseY - cursorY) * 0.2;
  
  followerX += (mouseX - followerX) * 0.1;
  followerY += (mouseY - followerY) * 0.1;

  if (cursor) {
    cursor.style.left = `${cursorX}px`;
    cursor.style.top = `${cursorY}px`;
  }
  if (cursorFollower) {
    cursorFollower.style.left = `${followerX}px`;
    followerFollowerY = followerY; // Avoid variable collision
    cursorFollower.style.top = `${followerY}px`;
  }

  requestAnimationFrame(animateCursor);
}
animateCursor();

// Link Hover Effects for Custom Cursor
const hoverables = document.querySelectorAll('a, button, .tech-card, .tech-hotspot, .wishlist-btn, .filter-btn');
hoverables.forEach(link => {
  link.addEventListener('mouseenter', () => {
    document.body.classList.add('hovered-link');
  });
  link.addEventListener('mouseleave', () => {
    document.body.classList.remove('hovered-link');
  });
});

// --- SCROLL PROGRSS & STICKY HEADER & BACK TO TOP ---
const header = document.getElementById('header');
const scrollProgress = document.getElementById('scrollProgress');
const backToTop = document.getElementById('backToTop');

window.addEventListener('scroll', () => {
  const totalScroll = document.documentElement.scrollHeight - window.innerHeight;
  const currentScroll = window.scrollY;
  
  // Progress Bar
  if (totalScroll > 0) {
    const percentage = (currentScroll / totalScroll) * 100;
    scrollProgress.style.width = `${percentage}%`;
  }

  // Sticky Header
  if (currentScroll > 50) {
    header.classList.add('scrolled');
  } else {
    header.classList.remove('scrolled');
  }

  // Back to Top Button
  if (currentScroll > 400) {
    backToTop.classList.add('show');
  } else {
    backToTop.classList.remove('show');
  }
});

// --- MOBILE DRAWERS ---
const mobileDrawer = document.getElementById('mobileDrawer');
const menuToggle = document.getElementById('menuToggle');
const mobileClose = document.getElementById('mobileClose');

if (menuToggle && mobileDrawer) {
  menuToggle.addEventListener('click', () => {
    mobileDrawer.classList.add('open');
  });
}
if (mobileClose && mobileDrawer) {
  mobileClose.addEventListener('click', () => {
    mobileDrawer.classList.remove('open');
  });
}

function toggleMobileMenu() {
  if (mobileDrawer) {
    mobileDrawer.classList.remove('open');
  }
}

// --- DYNAMIC CART SIDEBAR SYSTEM ---
let cart = JSON.parse(localStorage.getItem('velocity_cart')) || [];
const cartCountBadge = document.getElementById('cartCount');
const cartCountTotal = document.getElementById('cartCountTotal');
const cartItemsList = document.getElementById('cartItemsList');
const cartSubtotal = document.getElementById('cartSubtotal');
const cartSidebar = document.getElementById('cartSidebar');
const cartOverlay = document.getElementById('cartOverlay');

// Cart Open/Close Event Hooks (Safely checked)
if (document.getElementById('cartBtn')) {
  document.getElementById('cartBtn').addEventListener('click', openCart);
}
if (document.getElementById('cartCloseBtn')) {
  document.getElementById('cartCloseBtn').addEventListener('click', closeCart);
}
if (document.getElementById('cartOverlay')) {
  document.getElementById('cartOverlay').addEventListener('click', closeCart);
}

function openCart() {
  cartSidebar.classList.add('open');
  cartOverlay.classList.add('open');
}

function closeCart() {
  cartSidebar.classList.remove('open');
  cartOverlay.classList.remove('open');
}

function addToCart(btn) {
  let name, price, img, size = 'US 9';

  // If clicked from a product card
  if (btn && btn.closest('.product-card')) {
    const card = btn.closest('.product-card');
    name = card.querySelector('.product-title').innerText.trim();
    const priceText = card.querySelector('.product-price').innerText.trim();
    price = parseFloat(priceText.replace('$', ''));
    const imgElement = card.querySelector('.product-img-wrapper img');
    img = imgElement ? imgElement.getAttribute('src') : 'assets/hero_sneaker.png';
  } else {
    // If clicked from the Quick View modal
    name = document.getElementById('quickViewTitle').innerText.trim();
    const priceText = document.getElementById('quickViewPrice').innerText.trim();
    price = parseFloat(priceText.replace('$', ''));
    img = document.getElementById('quickViewImg').getAttribute('src');
    
    // Get selected size from active size button
    const activeSizeBtn = document.querySelector('.size-btn.active');
    size = activeSizeBtn ? 'US ' + activeSizeBtn.innerText.trim() : 'US 9';
  }

  addItemToCartArray(name, price, img, size);
  openCart(); // Automatically open cart drawer for premium response!
}

function addItemToCartArray(name, price, img, size) {
  // Check if item already exists in cart with same size
  const existingItem = cart.find(item => item.name === name && item.size === size);
  
  if (existingItem) {
    existingItem.quantity++;
  } else {
    cart.push({
      name: name,
      price: price,
      img: img,
      size: size,
      quantity: 1
    });
  }

  // Update badge badge scales animation
  if (cartCountBadge) {
    cartCountBadge.style.transform = 'scale(1.3)';
    setTimeout(() => {
      cartCountBadge.style.transform = 'scale(1)';
    }, 200);
  }

  renderCart();
}

function updateQuantity(name, size, delta) {
  const item = cart.find(item => item.name === name && item.size === size);
  if (item) {
    item.quantity += delta;
    if (item.quantity <= 0) {
      removeFromCart(name, size);
      return;
    }
  }
  renderCart();
}

function removeFromCart(name, size) {
  cart = cart.filter(item => !(item.name === name && item.size === size));
  renderCart();
}

function renderCart() {
  // Persist cart to LocalStorage
  localStorage.setItem('velocity_cart', JSON.stringify(cart));

  // Update badges count
  const totalItemsCount = cart.reduce((acc, item) => acc + item.quantity, 0);
  if (cartCountBadge) cartCountBadge.innerText = totalItemsCount;
  if (cartCountTotal) cartCountTotal.innerText = totalItemsCount;

  // Render sidebar drawer if it exists on page
  if (cartItemsList) {
    // Clear list
    cartItemsList.innerHTML = '';

    if (cart.length === 0) {
      // Render Empty State
      cartItemsList.innerHTML = `
        <div class="cart-empty-state">
          <i data-lucide="shopping-bag" style="width: 48px; height: 48px; stroke-width: 1.5; color: var(--color-gray-medium); margin-bottom: 1rem;"></i>
          <p>Your bag is currently empty.</p>
          <button class="btn-primary" style="margin-top: 1.5rem; padding: 0.8rem 1.8rem;" onclick="closeCart();">Continue Shopping</button>
        </div>
      `;
      if (cartSubtotal) cartSubtotal.innerText = '$0.00';
      lucide.createIcons();
    } else {
      // Render Items
      cart.forEach(item => {
        const card = document.createElement('div');
        card.className = 'cart-item-card';
        card.innerHTML = `
          <button class="cart-item-remove" onclick="removeFromCart('${item.name}', '${item.size}')"><i data-lucide="trash-2" style="width: 18px; height: 18px;"></i></button>
          <div class="cart-item-img">
            <img src="${item.img}" alt="${item.name}">
          </div>
          <div class="cart-item-info">
            <div>
              <h4 class="cart-item-title">${item.name}</h4>
              <span class="cart-item-size">Size: ${item.size}</span>
            </div>
            <div class="cart-item-qty-row">
              <div class="qty-selector">
                <button class="qty-btn" onclick="updateQuantity('${item.name}', '${item.size}', -1)">-</button>
                <span class="qty-val">${item.quantity}</span>
                <button class="qty-btn" onclick="updateQuantity('${item.name}', '${item.size}', 1)">+</button>
              </div>
              <span class="cart-item-price">$${(item.price * item.quantity).toFixed(2)}</span>
            </div>
          </div>
        `;
        cartItemsList.appendChild(card);
      });

      // Calculate Subtotal
      const totalSubtotal = cart.reduce((acc, item) => acc + (item.price * item.quantity), 0);
      if (cartSubtotal) cartSubtotal.innerText = `$${totalSubtotal.toFixed(2)}`;
      
      lucide.createIcons();
    }
  }

  // Update Checkout Summary page values if on Checkout Page
  if (document.getElementById('checkoutSummaryItems')) {
    initCheckoutPage();
  }
}

// --- WISHLIST TOGGLE ---
function toggleWishlist(btn) {
  btn.classList.toggle('active');
  const icon = btn.querySelector('i');
  if (btn.classList.contains('active')) {
    icon.style.fill = '#ff3366';
  } else {
    icon.style.fill = 'none';
  }
}

// --- NEW ARRIVALS FILTERING ---
function filterProducts(category, btn) {
  // Update Active Button Style
  const filterBtns = document.querySelectorAll('.filter-btn');
  filterBtns.forEach(b => b.classList.remove('active'));
  btn.classList.add('active');

  // Filter Cards
  const cards = document.querySelectorAll('#productGrid .product-card');
  cards.forEach(card => {
    const itemCategory = card.getAttribute('data-category');
    if (category === 'all' || itemCategory === category) {
      card.style.display = 'flex';
      card.style.opacity = '0';
      setTimeout(() => {
        card.style.opacity = '1';
        card.style.transform = 'translateY(0)';
      }, 50);
    } else {
      card.style.display = 'none';
    }
  });
}

// --- TECHNOLOGY INTERACTION ---
const techImages = {
  0: 'assets/hero_sneaker.png',
  1: 'assets/sneaker_1.png',
  2: 'assets/sneaker_2.png'
};

function activateTechCard(index) {
  const cards = document.querySelectorAll('.tech-card');
  cards.forEach((card, idx) => {
    if (idx === index) {
      card.classList.add('active');
    } else {
      card.classList.remove('active');
    }
  });

  // Switch display shoe image with subtle scale transition
  const shoeImg = document.getElementById('techShoeImg');
  if (shoeImg) {
    shoeImg.style.transform = 'scale(0.8) rotate(-15deg)';
    shoeImg.style.opacity = '0.5';
    setTimeout(() => {
      shoeImg.src = techImages[index];
      shoeImg.style.transform = 'scale(1.0) rotate(0deg)';
      shoeImg.style.opacity = '1';
    }, 250);
  }
}

// --- BESTSELLERS SLIDER CONTROLS ---
const slider = document.getElementById('sliderContainer');
const prevBtn = document.getElementById('slidePrev');
const nextBtn = document.getElementById('slideNext');

if (slider && prevBtn && nextBtn) {
  prevBtn.addEventListener('click', () => {
    slider.scrollBy({ left: -350, behavior: 'smooth' });
  });

  nextBtn.addEventListener('click', () => {
    slider.scrollBy({ left: 350, behavior: 'smooth' });
  });
}

// --- TESTIMONIAL SLIDER ---
let activeTestimonialIndex = 0;
const testimonialCards = document.querySelectorAll('.testimonial-card');
const testimonialDots = document.querySelectorAll('.testimonial-dot');

function setTestimonial(index) {
  activeTestimonialIndex = index;
  testimonialCards.forEach((card, idx) => {
    if (idx === index) {
      card.classList.add('active');
    } else {
      card.classList.remove('active');
    }
  });
  testimonialDots.forEach((dot, idx) => {
    if (idx === index) {
      dot.classList.add('active');
    } else {
      dot.classList.remove('active');
    }
  });
}

// Auto transition testimonials
if (testimonialCards.length > 0) {
  setInterval(() => {
    activeTestimonialIndex = (activeTestimonialIndex + 1) % testimonialCards.length;
    setTestimonial(activeTestimonialIndex);
  }, 6000);
}

// --- COUNTDOWN TIMER (LIMITED EDITION) ---
const countdownDate = new Date();
countdownDate.setDate(countdownDate.getDate() + 7); // Set to 7 days from now

function updateCountdown() {
  const daysEl = document.getElementById('days');
  const hoursEl = document.getElementById('hours');
  const minutesEl = document.getElementById('minutes');
  const secondsEl = document.getElementById('seconds');

  if (!daysEl || !hoursEl || !minutesEl || !secondsEl) return;

  const now = new Date().getTime();
  const distance = countdownDate.getTime() - now;

  const days = Math.floor(distance / (1000 * 60 * 60 * 24));
  const hours = Math.floor((distance % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60));
  const minutes = Math.floor((distance % (1000 * 60 * 60)) / (1000 * 60));
  const seconds = Math.floor((distance % (1000 * 60)) / 1000);

  daysEl.innerText = String(days).padStart(2, '0');
  hoursEl.innerText = String(hours).padStart(2, '0');
  minutesEl.innerText = String(minutes).padStart(2, '0');
  secondsEl.innerText = String(seconds).padStart(2, '0');
}
if (document.getElementById('days')) {
  setInterval(updateCountdown, 1000);
  updateCountdown();
}

// --- QUICK VIEW MODAL CONTROLS ---
const quickViewModal = document.getElementById('quickViewModal');
const quickViewTitle = document.getElementById('quickViewTitle');
const quickViewPrice = document.getElementById('quickViewPrice');
const quickViewImg = document.getElementById('quickViewImg');
const quickViewDesc = document.getElementById('quickViewDesc');

function openQuickView(title, price, imgSource, description) {
  if (quickViewTitle && quickViewPrice && quickViewImg && quickViewDesc && quickViewModal) {
    quickViewTitle.innerText = title;
    quickViewPrice.innerText = price;
    quickViewImg.src = imgSource;
    quickViewDesc.innerText = description;
    quickViewModal.classList.add('open');
  }
}

function closeQuickView() {
  if (quickViewModal) {
    quickViewModal.classList.remove('open');
  }
}

function selectSize(btn) {
  const sizeBtns = document.querySelectorAll('.size-btn');
  sizeBtns.forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
}

// --- PRODUCT DETAIL PAGE LOGIC ---

// Swap product main image with thumbnail
function swapGalleryImage(thumbnail) {
  const thumbs = document.querySelectorAll('.thumbnail-item');
  thumbs.forEach(t => t.classList.remove('active'));
  thumbnail.classList.add('active');

  const mainDisplay = document.getElementById('mainDisplayImg');
  const clickedImg = thumbnail.querySelector('img').src;
  
  if (mainDisplay) {
    mainDisplay.style.opacity = '0.3';
    mainDisplay.style.transform = 'scale(0.85) rotate(-15deg)';
    setTimeout(() => {
      mainDisplay.src = clickedImg;
      mainDisplay.style.opacity = '1';
      mainDisplay.style.transform = 'scale(1) rotate(-15deg)';
    }, 200);
  }
}

// Swap color edition
function swapColorVariant(swatch) {
  const swatches = document.querySelectorAll('.color-swatch-btn');
  swatches.forEach(s => s.classList.remove('active'));
  swatch.classList.add('active');

  // Update name tag
  const colorName = swatch.getAttribute('data-color-name');
  const activeColorName = document.getElementById('activeColorName');
  if (activeColorName) activeColorName.innerText = colorName;

  // Set Theme Class on Body (Volt/Cyan/Black accent shift)
  const theme = swatch.getAttribute('data-color-theme');
  document.body.className = document.body.className.replace(/\btheme-\S+/g, '');
  document.body.classList.add('theme-' + theme);

  // Update gallery images
  const mainAsset = swatch.getAttribute('data-main-asset');
  const t1 = swatch.getAttribute('data-thumb-1');
  const t2 = swatch.getAttribute('data-thumb-2');
  const t3 = swatch.getAttribute('data-thumb-3');

  const mainDisplay = document.getElementById('mainDisplayImg');
  if (mainDisplay) mainDisplay.src = mainAsset;

  const thumbs = document.querySelectorAll('.thumbnail-list .thumbnail-item');
  if (thumbs.length >= 3) {
    thumbs[0].querySelector('img').src = t1;
    thumbs[1].querySelector('img').src = t2;
    thumbs[2].querySelector('img').src = t3;
    
    // Reset active thumb
    thumbs.forEach(t => t.classList.remove('active'));
    thumbs[0].classList.add('active');
  }
}

// Size Selection on details page
function selectDetailSize(btn) {
  const btns = document.querySelectorAll('.size-swatch-btn');
  btns.forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
}

// Qty Adjust on details page
let detailQty = 1;
function adjustDetailQty(delta) {
  detailQty += delta;
  if (detailQty < 1) detailQty = 1;
  const val = document.getElementById('detailQtyValue');
  if (val) val.innerText = detailQty;
}

// Add to Cart from Detail Page
function addDetailPageToCart() {
  const name = document.getElementById('detailProductTitle').innerText.trim();
  const priceText = document.getElementById('detailProductPrice').innerText.trim();
  const price = parseFloat(priceText.replace('$', ''));
  const img = document.getElementById('mainDisplayImg').getAttribute('src');
  
  const activeSizeBtn = document.querySelector('.size-swatch-btn.active');
  const size = activeSizeBtn ? 'US ' + activeSizeBtn.innerText.trim() : 'US 9';

  // Add the item to cart array with the designated quantity
  for (let i = 0; i < detailQty; i++) {
    addItemToCartArray(name, price, img, size);
  }
  
  openCart();
}

// Accordion Toggles
function toggleAccordion(trigger) {
  const isOpen = trigger.classList.contains('active');
  
  // Close all other accordions
  const allTriggers = document.querySelectorAll('.accordion-trigger');
  allTriggers.forEach(t => {
    t.classList.remove('active');
    const content = t.nextElementSibling;
    if (content) content.style.maxHeight = null;
  });

  if (!isOpen) {
    trigger.classList.add('active');
    const content = trigger.nextElementSibling;
    if (content) {
      content.style.maxHeight = content.scrollHeight + 'px';
    }
  }
}

// --- CHECKOUT PAGE MOCKUP ENGINE ---
let promoDiscountApplied = false;

function initCheckoutPage() {
  const summaryList = document.getElementById('checkoutSummaryItems');
  if (!summaryList) return;

  summaryList.innerHTML = '';
  
  if (cart.length === 0) {
    summaryList.innerHTML = `<p style="color: var(--color-gray-medium); text-align: center; padding: 2rem 0;">No speed gear added yet.</p>`;
    updateCheckoutTotals(0);
    return;
  }

  cart.forEach(item => {
    const row = document.createElement('div');
    row.className = 'checkout-summary-item';
    row.innerHTML = `
      <div class="summary-item-img">
        <img src="${item.img}" alt="${item.name}">
      </div>
      <div class="summary-item-info">
        <h4 class="summary-item-title">${item.name}</h4>
        <div class="summary-item-meta">Size: ${item.size} | Qty: ${item.quantity}</div>
      </div>
      <span class="summary-item-price">$${(item.price * item.quantity).toFixed(2)}</span>
    `;
    summaryList.appendChild(row);
  });

  const subtotal = cart.reduce((acc, item) => acc + (item.price * item.quantity), 0);
  updateCheckoutTotals(subtotal);
}

function updateCheckoutTotals(subtotal) {
  const summarySubtotal = document.getElementById('summarySubtotal');
  const summaryTax = document.getElementById('summaryTax');
  const summaryTotal = document.getElementById('summaryTotal');
  const promoRow = document.getElementById('promoRow');
  const summaryDiscount = document.getElementById('summaryDiscount');

  if (!summarySubtotal || !summaryTax || !summaryTotal) return;

  summarySubtotal.innerText = `$${subtotal.toFixed(2)}`;

  let discount = 0;
  if (promoDiscountApplied) {
    discount = subtotal * 0.20;
    if (promoRow && summaryDiscount) {
      promoRow.style.display = 'flex';
      summaryDiscount.innerText = `-$${discount.toFixed(2)}`;
    }
  } else {
    if (promoRow) promoRow.style.display = 'none';
  }

  const taxableAmount = subtotal - discount;
  const tax = taxableAmount * 0.08;
  const finalTotal = taxableAmount + tax;

  summaryTax.innerText = `$${tax.toFixed(2)}`;
  summaryTotal.innerText = `$${finalTotal.toFixed(2)}`;
}

// CC Card Mirror and Form Formatters
function updateCardNumber(val) {
  let clean = val.replace(/\D/g, '');
  let formatted = '';
  for (let i = 0; i < clean.length; i++) {
    if (i > 0 && i % 4 === 0) formatted += ' ';
    formatted += clean[i];
  }
  document.getElementById('cardNumInput').value = formatted.substring(0, 19);
  document.getElementById('cardNumDisplay').innerText = formatted || '•••• •••• •••• ••••';
}

function updateCardHolder(val) {
  document.getElementById('cardHolderDisplay').innerText = val.toUpperCase() || 'YOUR FULL NAME';
}

function updateCardExpiry(val) {
  let clean = val.replace(/\D/g, '');
  let formatted = clean;
  if (clean.length > 2) {
    formatted = clean.substring(0, 2) + '/' + clean.substring(2, 4);
  }
  document.getElementById('cardExpiryInput').value = formatted.substring(0, 5);
  document.getElementById('cardExpiryDisplay').innerText = formatted || 'MM/YY';
}

function updateCardCvv(val) {
  let clean = val.replace(/\D/g, '');
  document.getElementById('cardCvvInput').value = clean.substring(0, 4);
  document.getElementById('cardCvvDisplay').innerText = clean ? '•'.repeat(clean.length) : '•••';
}

function flipCard(shouldFlip) {
  const card = document.getElementById('creditCard3D');
  if (!card) return;
  if (shouldFlip) {
    card.classList.add('flipped');
  } else {
    card.classList.remove('flipped');
  }
}

// Promo Code validation
function applyPromoCode() {
  const input = document.getElementById('promoInput');
  const feedback = document.getElementById('promoFeedback');
  if (!input || !feedback) return;

  const code = input.value.trim().toUpperCase();
  if (code === 'VELOCITY20') {
    promoDiscountApplied = true;
    feedback.className = 'promo-feedback success';
    feedback.innerText = 'Promo applied: 20% Discount Loaded.';
    renderCart(); // recalculates subtotal and triggers total update
  } else {
    feedback.className = 'promo-feedback error';
    feedback.innerText = 'Invalid promo coupon.';
  }
}

// Submit Checkout
function submitCheckout(event) {
  event.preventDefault();
  
  const totalAmountText = document.getElementById('summaryTotal').innerText;
  
  // Set Success Modal values
  document.getElementById('receiptAmount').innerText = totalAmountText;
  
  // Create randomized order Reference ID
  const refNum = 'VEL-' + Math.floor(100000 + Math.random() * 900000);
  document.getElementById('receiptOrderId').innerText = '#' + refNum;

  // Open successful checkout overlay modal
  const successModal = document.getElementById('orderSuccessModal');
  if (successModal) successModal.classList.add('open');
}

function closeSuccessModal() {
  // Clear the Cart completely
  cart = [];
  renderCart();
  
  // Close modal and redirect back to arrivals catalog
  const successModal = document.getElementById('orderSuccessModal');
  if (successModal) successModal.classList.remove('open');
  location.href = 'index.html#arrivals';
}

// Initialize Checkout Summary on load
document.addEventListener('DOMContentLoaded', () => {
  if (document.getElementById('checkoutSummaryItems')) {
    initCheckoutPage();
  }
});
