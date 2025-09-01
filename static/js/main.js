async function searchProducts(q = "") {
  const res = await fetch('/api/products?q=' + encodeURIComponent(q));
  const data = await res.json();
  return data;
}

document.addEventListener('DOMContentLoaded', async () => {
  const btn = document.getElementById('search-butt');
  const input = document.getElementById('nav-search');
  const cont = document.querySelector('.items');

  // Load all products on page open
  const items = await searchProducts("");
  renderProducts(items, cont);

  // Search button
  if (btn && input) {
    btn.addEventListener('click', async () => {
      const q = input.value.trim();
      const items = await searchProducts(q);
      renderProducts(items, cont);
    });
  }

  // Admin check → show Admin Panel button
  try {
    const res = await fetch('/api/me');
    if (res.ok) {
      const user = await res.json();
      if (user && user.is_admin) {
        const nav = document.querySelector('.nav-bar');
        if (nav) {
          const adminBtn = document.createElement('div');
          adminBtn.className = 'nav-admin border';
          adminBtn.innerHTML = `<a href="/admin" style="text-decoration:none;color:white;">Admin Panel</a>`;
          nav.appendChild(adminBtn);
        }
      }
    }
  } catch (e) {
    console.error('admin check failed', e);
  }
});

function renderProducts(items, cont) {
  if (!cont) return;
  cont.innerHTML = '';
  items.forEach(p => {
    const box = document.createElement('div');
    box.className = 'box';
    const imgSrc = p.image || '/static/images/placeholder.png';
    box.innerHTML = `
      <div class="box-content">
        <h2>${escapeHtml(p.title || '')}</h2>
        <div class="box-img">
          <img src="${imgSrc}" alt="${escapeHtml(p.title || '')}" 
               onerror="this.onerror=null;this.src='/static/images/placeholder.png'">
        </div>
        <p>${escapeHtml(p.description || '')}</p>
        <p>₹ ${Number(p.price || 0).toFixed(2)}</p>
        <button onclick="addToCart(${p.id})">Add to cart</button>
      </div>`;
    cont.appendChild(box);
  });
}

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

async function addToCart(productId) {
  try {
    const res = await fetch('/api/cart', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ product_id: productId, quantity: 1 })
    });
    if (res.status === 401) {
      window.location.href = '/login'; // not logged in
      return;
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      alert('Error adding to cart: ' + (err.error || res.status));
      return;
    }
    alert('Added to cart');
  } catch (e) {
    alert('Network error adding to cart');
  }
}
