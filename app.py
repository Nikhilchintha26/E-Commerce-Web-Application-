# app.py
import os
import functools
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import requests

# ---------- App config ----------
app = Flask(__name__, static_folder="static", template_folder="templates")
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///amazon.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ---------- Models ----------
class User(db.Model, UserMixin):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class CartItem(db.Model):
    __tablename__ = "cart_items"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), index=True, nullable=False)
    # snapshot of external product
    product_external_id = db.Column(db.Integer, nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    price = db.Column(db.Float, nullable=False, default=0.0)
    image = db.Column(db.String(1000), nullable=True)
    quantity = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Stock(db.Model):
    __tablename__ = "stock"
    id = db.Column(db.Integer, primary_key=True)
    product_external_id = db.Column(db.Integer, unique=True, nullable=False, index=True)
    active = db.Column(db.Boolean, default=True)
    stock_qty = db.Column(db.Integer, default=999)

class Order(db.Model):
    __tablename__ = "orders"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='placed')  # placed, shipped, out, delivered
    items = db.relationship('OrderItem', backref='order', cascade="all, delete-orphan")

class OrderItem(db.Model):
    __tablename__ = "order_items"
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'))
    # snapshot fields (we do not require a local Product table)
    product_external_id = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(255), nullable=False)
    price = db.Column(db.Float, nullable=False, default=0.0)
    image = db.Column(db.String(1000), nullable=True)
    quantity = db.Column(db.Integer, default=1)

    @property
    def product(self):
        # make template code like item.product.title work
        return {"title": self.title, "price": self.price, "image": self.image}

# ---------- Login ----------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------- Helpers ----------
DUMMY_API = "https://dummyjson.com/products"

def fetch_products_from_api(q=None, limit=24):
    try:
        if q:
            r = requests.get(f"{DUMMY_API}/search", params={"q": q, "limit": limit}, timeout=8)
        else:
            r = requests.get(DUMMY_API, params={"limit": limit}, timeout=8)
        r.raise_for_status()
        data = r.json().get("products", [])
        items = []
        for p in data:
            image_url = p.get("thumbnail") or (p.get("images") or [None])[0]
            items.append({
                "id": p.get("id"),
                "title": p.get("title"),
                "description": p.get("description"),
                "price": float(p.get("price", 0)),
                "image": image_url,
                "category": p.get("category")
            })
        # merge admin stock info
        if items:
            ids = [it["id"] for it in items if it.get("id") is not None]
            stocks = {s.product_external_id: s for s in Stock.query.filter(Stock.product_external_id.in_(ids)).all()}
            for it in items:
                st = stocks.get(it["id"])
                it["active"] = True if st is None else bool(st.active)
                it["stock"] = None if st is None else int(st.stock_qty)
        return items
    except Exception as e:
        print("fetch_products_from_api error:", e)
        return []

def fetch_one_product(pid: int):
    try:
        r = requests.get(f"{DUMMY_API}/{pid}", timeout=8)
        r.raise_for_status()
        p = r.json()
        image_url = p.get("thumbnail") or (p.get("images") or [None])[0]
        return {
            "id": p.get("id"),
            "title": p.get("title"),
            "description": p.get("description"),
            "price": float(p.get("price", 0)),
            "image": image_url,
            "category": p.get("category")
        }
    except Exception as e:
        print("fetch_one_product error:", e)
        return None

def admin_required(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            return jsonify({"error": "admin_only"}), 403
        return fn(*args, **kwargs)
    return wrapper

# ---------- Pages ----------
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/home')
def home():
    return render_template('home.html')

@app.route('/cart')
@login_required
def cart_page():
    return render_template('cart.html')

@app.route('/orders')
@login_required
def orders_page():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('orders.html', orders=orders)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')
    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return render_template('login.html', error="Invalid email or password", email=email)
    login_user(user)
    return redirect(url_for('index'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html')
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')
    if not name or not email or not password:
        return render_template('register.html', error="All fields are required", name=name, email=email)
    if User.query.filter_by(email=email).first():
        return render_template('register.html', error="Email already in use", name=name, email=email)
    is_first_user = (User.query.count() == 0)
    u = User(name=name, email=email, password_hash=generate_password_hash(password), is_admin=is_first_user)
    db.session.add(u)
    db.session.commit()
    login_user(u)
    return redirect(url_for('index'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# ---------- API: me / products ----------
@app.route('/api/me')
def api_me():
    if not current_user.is_authenticated:
        return jsonify(None), 200
    return jsonify({"id": current_user.id, "name": current_user.name, "email": current_user.email, "is_admin": current_user.is_admin})

@app.route('/api/products')
def api_products():
    q = request.args.get('q', '').strip()
    items = fetch_products_from_api(q=q if q else None, limit=48)
    filtered = [it for it in items if it.get("active", True) and (it.get("stock", 1) is None or it.get("stock", 1) > 0)]
    return jsonify(filtered)

# ---------- API: cart ----------
@app.route('/api/cart', methods=['GET', 'POST'])
@login_required
def api_cart():
    if request.method == 'GET':
        items = CartItem.query.filter_by(user_id=current_user.id).order_by(CartItem.id.desc()).all()
        def to_dict(ci):
            return {"id": ci.id, "product": {"id": ci.product_external_id, "title": ci.title, "price": ci.price, "image": ci.image}, "quantity": ci.quantity}
        return jsonify([to_dict(x) for x in items])

    # POST add item to cart (snapshot product data)
    data = request.get_json(silent=True) or {}
    pid = data.get('product_id')
    qty = int(data.get('quantity', 1))
    if not pid:
        return jsonify({"error": "product_id_required"}), 400

    prod = fetch_one_product(pid)
    if not prod:
        return jsonify({"error": "product_not_found"}), 404

    st = Stock.query.filter_by(product_external_id=pid).first()
    if st and (not st.active or st.stock_qty <= 0):
        return jsonify({"error": "out_of_stock"}), 409

    existing = CartItem.query.filter_by(user_id=current_user.id, product_external_id=pid).first()
    if existing:
        existing.quantity += qty
        db.session.add(existing)
    else:
        ci = CartItem(user_id=current_user.id, product_external_id=pid, title=prod['title'], price=prod['price'], image=prod['image'], quantity=qty)
        db.session.add(ci)

    if st:
        st.stock_qty = max(0, st.stock_qty - qty)
        db.session.add(st)

    db.session.commit()
    return jsonify({"ok": True})

@app.route('/api/cart/<int:cart_item_id>', methods=['DELETE'])
@login_required
def api_cart_delete(cart_item_id):
    ci = CartItem.query.filter_by(id=cart_item_id, user_id=current_user.id).first()
    if not ci:
        return jsonify({"error": "not_found"}), 404
    st = Stock.query.filter_by(product_external_id=ci.product_external_id).first()
    if st:
        st.stock_qty += ci.quantity
        db.session.add(st)
    db.session.delete(ci)
    db.session.commit()
    return jsonify({"ok": True})

# ---------- API: checkout ----------
@app.route('/api/checkout', methods=['POST'])
@login_required
def api_checkout():
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    if not cart_items:
        return jsonify({"error": "cart_empty"}), 400

    order = Order(user_id=current_user.id, status="placed")
    db.session.add(order)
    db.session.flush()  # get order.id

    for ci in cart_items:
        oi = OrderItem(order_id=order.id, product_external_id=ci.product_external_id, title=ci.title, price=ci.price, image=ci.image, quantity=ci.quantity)
        db.session.add(oi)
        db.session.delete(ci)

    db.session.commit()
    return jsonify({"success": True, "order_id": order.id})

# ---------- API: orders (JSON) ----------
@app.route('/api/orders')
@login_required
def api_orders():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.id.desc()).all()
    out = []
    for o in orders:
        out.append({
            "id": o.id,
            "created_at": o.created_at.strftime("%Y-%m-%d %H:%M"),
            "status": o.status,
            "total_price": sum(it.quantity * it.price for it in o.items),
            "items": [{"title": it.title, "price": it.price, "quantity": it.quantity, "image": it.image} for it in o.items]
        })
    return jsonify(out)

# ---------- ADMIN ----------
@app.route('/admin')
@login_required
def admin_page():
    if not current_user.is_admin:
        return redirect(url_for('index'))
    return render_template('admin.html')

@app.route('/api/admin/stock', methods=['GET'])
@login_required
@admin_required
def admin_stock_list():
    rows = Stock.query.order_by(Stock.product_external_id.asc()).all()
    return jsonify([{"product_external_id": r.product_external_id, "active": r.active, "stock_qty": r.stock_qty} for r in rows])

@app.route('/api/admin/stock', methods=['POST'])
@login_required
@admin_required
def admin_stock_upsert():
    data = request.get_json(force=True)
    pid = int(data.get("product_external_id"))
    active = bool(data.get("active", True))
    stock_qty = int(data.get("stock_qty", 0))
    row = Stock.query.filter_by(product_external_id=pid).first()
    if not row:
        row = Stock(product_external_id=pid, active=active, stock_qty=stock_qty)
    else:
        row.active = active
        row.stock_qty = stock_qty
    db.session.add(row)
    db.session.commit()
    return jsonify({"ok": True})

@app.route('/api/admin/users')
@login_required
@admin_required
def admin_users():
    rows = User.query.order_by(User.id.asc()).all()
    return jsonify([{"id": u.id, "name": u.name, "email": u.email, "is_admin": u.is_admin, "created_at": u.created_at.isoformat()} for u in rows])

# ---------- Startup ----------
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)
