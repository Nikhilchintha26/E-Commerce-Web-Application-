document.addEventListener('DOMContentLoaded', renderCart);

// Fetch current user's cart
async function fetchCart() {
  const res = await fetch('/api/cart');
  if (res.status === 401) {
    window.location.href = '/login';
    return null;
  }
  if (!res.ok) return null;
  return await res.json();
}

// Normalize item structure
function safeItem(item) {
  const p = item.product || item;
  return {
    id: item.id,
    pid: p.id,
    title: p.title || 'Unknown product',
    price: Number(p.price || 0),
    image: p.image || '/static/images/placeholder.png',
    quantity: Number(item.quantity || 1)
  };
}

// Render the cart UI
async function renderCart() {
  const cont = document.getElementById('cart-items');
  const totalDiv = document.getElementById('cart-total');
  cont.innerHTML = '';
  totalDiv.innerHTML = '';

  const list = await fetchCart();
  if (!list) {
    cont.innerHTML = '<p class="error-msg">⚠ Failed to load cart.</p>';
    return;
  }
  if (list.length === 0) {
    cont.innerHTML = '<h3 class="empty-msg">Your cart is empty 🛒</h3>';
    return;
  }

  let grand = 0;
  list.forEach(row => {
    const p = safeItem(row);
    grand += p.price * p.quantity;

    const box = document.createElement('div');
    box.className = 'box';
    box.innerHTML = `
      <div class="box-content">
        <h2>${escapeHtml(p.title)}</h2>
        <div class="box-img">
          <img src="${p.image}" alt="${escapeHtml(p.title)}"
               onerror="this.onerror=null;this.src='/static/images/placeholder.png'">
        </div>
        <p>Price: <b>₹ ${p.price.toFixed(2)}</b></p>
        <p>Quantity: <b>${p.quantity}</b></p>
        <p>Subtotal: <b>₹ ${(p.price * p.quantity).toFixed(2)}</b></p>
        <div class="cart-actions">
          <button onclick="removeItem(${p.id})">Remove</button>
        </div>
      </div>`;
    cont.appendChild(box);
  });

  totalDiv.innerHTML = `
    <div class="cart-total-bar">
      <div><b>Grand total: ₹ ${grand.toFixed(2)}</b></div>
      <a href="/" class="nav-btn">⬅ Back to Home</a>
      <button id="checkout-btn" class="nav-btn">Proceed to Checkout</button>
    </div>
  `;

  // Attach checkout logic
  document.getElementById('checkout-btn').addEventListener('click', checkout);
}

// Remove item from cart
async function removeItem(id) {
  const res = await fetch('/api/cart/' + id, { method: 'DELETE' });
  if (res.ok) {
    renderCart();
  } else {
    alert('❌ Failed to remove item');
  }
}

// Checkout function
async function checkout() {
  try {
    const r = await fetch("/api/checkout", { method: "POST" });
    if (r.ok) {
      const j = await r.json();
      alert("✅ Order placed successfully!\nOrder ID: " + j.order_id);
      window.location.href = "/orders";
    } else {
      const err = await r.json().catch(() => ({}));
      alert("❌ Checkout failed: " + (err.error || r.statusText));
    }
  } catch (e) {
    alert("⚠ Unexpected error: " + e.message);
  }
}

// Escape HTML (to avoid injection)
function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
