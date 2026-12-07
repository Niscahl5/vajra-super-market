import os, sqlite3, json
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
import uuid

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
DB = os.path.join(os.path.dirname(__file__), "vajra.db")

# Vajra image uploads
UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

SHOP_WHATSAPP = os.environ.get("SHOP_WHATSAPP", "")  # international digits, e.g. 91XXXXXXXXXX
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]

SAMPLE_PRODUCTS = [
    ("Rice (1 kg)", "Staples", 65, "https://images.unsplash.com/photo-1586201375761-83865001e31c?w=600"),
    ("Toor Dal (1 kg)", "Staples", 145, "https://images.unsplash.com/photo-1515543904379-3d757df ಸ್ವ?w=600"),
    ("Wheat Flour (1 kg)", "Staples", 48, "https://images.unsplash.com/photo-1627485937980-221c88ac04f9?w=600"),
    ("Tomato (1 kg)", "Vegetables", 35, "https://images.unsplash.com/photo-1546094096-0df4bcaaa337?w=600"),
    ("Potato (1 kg)", "Vegetables", 32, "https://images.unsplash.com/photo-1518977676601-b53f82aba655?w=600"),
    ("Onion (1 kg)", "Vegetables", 40, "https://images.unsplash.com/photo-1508747703725-719777637510?w=600"),
    ("Apple (1 kg)", "Fruits", 180, "https://images.unsplash.com/photo-1560806887-1e4cd0b6cbd6?w=600"),
    ("Banana (1 dozen)", "Fruits", 60, "https://images.unsplash.com/photo-1571771894821-ce9b6c11b08e?w=600"),
    ("Milk (1 litre)", "Dairy", 30, "https://images.unsplash.com/photo-1563636619-e9143da7973b?w=600"),
]
# Replace final sample with safe, editable values.


def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            category TEXT NOT NULL, price REAL NOT NULL, image TEXT DEFAULT '',
            active INTEGER DEFAULT 1)""")
        con.execute("""CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT, customer TEXT NOT NULL,
            phone TEXT NOT NULL, address TEXT NOT NULL, items TEXT NOT NULL,
            total REAL NOT NULL, status TEXT DEFAULT 'New',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        con.execute("""CREATE TABLE IF NOT EXISTS customers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")

        # Stock management migration
        product_columns = [r["name"] for r in con.execute("PRAGMA table_info(products)")]
        if "stock" not in product_columns:
            con.execute("ALTER TABLE products ADD COLUMN stock INTEGER NOT NULL DEFAULT 0")

        order_columns = [r["name"] for r in con.execute("PRAGMA table_info(orders)")]
        if "stock_items" not in order_columns:
            con.execute("ALTER TABLE orders ADD COLUMN stock_items TEXT NOT NULL DEFAULT ''")
        if "stock_restored" not in order_columns:
            con.execute("ALTER TABLE orders ADD COLUMN stock_restored INTEGER NOT NULL DEFAULT 1")
        if "payment_method" not in order_columns:
            con.execute("ALTER TABLE orders ADD COLUMN payment_method TEXT NOT NULL DEFAULT 'COD'")
        if "payment_status" not in order_columns:
            con.execute("ALTER TABLE orders ADD COLUMN payment_status TEXT NOT NULL DEFAULT 'Pending'")
        if "customer_id" not in order_columns:
            con.execute("ALTER TABLE orders ADD COLUMN customer_id INTEGER")

        if con.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            con.executemany("INSERT INTO products(name,category,price,image) VALUES(?,?,?,?)", SAMPLE_PRODUCTS)

# Initialize database when loaded by Gunicorn or run directly.
init_db()

@app.context_processor
def inject_config():
    return {"shop_name": "Vajra Super Market"}


def customer_required():
    return session.get("customer_id") is not None


@app.route("/customer/register", methods=["GET", "POST"])
def customer_register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = "".join(c for c in request.form.get("phone", "") if c.isdigit())
        password = request.form.get("password", "")

        if not name or len(phone) != 10 or not phone.startswith(("6", "7", "8", "9")):
            flash("Enter a valid 10-digit Indian mobile number.")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.")
        else:
            try:
                with db() as con:
                    con.execute(
                        "INSERT INTO customers(name, phone, password_hash) VALUES(?,?,?)",
                        (name, phone, generate_password_hash(password))
                    )
                flash("Registration successful. Please log in.")
                return redirect(url_for("customer_login"))
            except sqlite3.IntegrityError:
                flash("This phone number is already registered.")

    return render_template("customer_register.html")


@app.route("/customer/login", methods=["GET", "POST"])
def customer_login():
    if request.method == "POST":
        phone = "".join(c for c in request.form.get("phone", "") if c.isdigit())
        password = request.form.get("password", "")

        with db() as con:
            customer = con.execute(
                "SELECT * FROM customers WHERE phone=?", (phone,)
            ).fetchone()

        if customer and check_password_hash(customer["password_hash"], password):
            session["customer_id"] = customer["id"]
            session["customer_name"] = customer["name"]
            session["customer_phone"] = customer["phone"]
            flash("Welcome back!")
            return redirect(url_for("home"))

        flash("Incorrect phone number or password.")

    return render_template("customer_login.html")


@app.route("/customer/change-password", methods=["GET", "POST"])
def customer_change_password():
    customer_id = session.get("customer_id")
    if not customer_id:
        flash("Please log in to change your password.")
        return redirect(url_for("customer_login"))

    if request.method == "POST":
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")

        with db() as con:
            customer = con.execute(
                "SELECT password_hash FROM customers WHERE id=?",
                (customer_id,)
            ).fetchone()

            if not customer:
                session.clear()
                flash("Please log in again.")
                return redirect(url_for("customer_login"))

            if not check_password_hash(customer["password_hash"], current):
                flash("Current password is incorrect.")
            elif len(new) < 8:
                flash("New password must contain at least 8 characters.")
            elif new != confirm:
                flash("New passwords do not match.")
            else:
                con.execute(
                    "UPDATE customers SET password_hash=? WHERE id=?",
                    (generate_password_hash(new), customer_id)
                )
                flash("Your password has been changed successfully.")
                return redirect(url_for("home"))

    return render_template("customer_password.html")


@app.route("/customer/logout")
def customer_logout():
    session.pop("customer_id", None)
    session.pop("customer_name", None)
    session.pop("customer_phone", None)
    flash("You have logged out.")
    return redirect(url_for("home"))


@app.route("/customer/orders")
def customer_orders():
    customer_id = session.get("customer_id")
    if not customer_id:
        return jsonify(ok=False, error="Please log in."), 401

    with db() as con:
        rows = con.execute(
            """SELECT id, customer, total, status, payment_method,
                      payment_status, created_at
               FROM orders
               WHERE customer_id=?
               ORDER BY id DESC
               LIMIT 20""",
            (customer_id,)
        ).fetchall()

    return jsonify(ok=True, orders=[dict(row) for row in rows])


@app.route("/")
def home():
    with db() as con:
        products = con.execute("SELECT * FROM products WHERE active=1 ORDER BY category,name").fetchall()
    return render_template("index.html", products=products)

@app.route("/place-order", methods=["POST"])
def place_order():
    data = request.get_json(silent=True) or {}
    customer, phone, address = (data.get(k, "").strip() for k in ("customer", "phone", "address"))
    customer_id = session.get("customer_id")

    if not customer_id:
        return jsonify(ok=False, error="Please log in to place an order."), 401

    if customer_id:
        with db() as con:
            account = con.execute(
                "SELECT name, phone FROM customers WHERE id=?", (customer_id,)
            ).fetchone()
        if account is None:
            session.pop("customer_id", None)
            session.pop("customer_name", None)
            session.pop("customer_phone", None)
            return jsonify(ok=False, error="Please log in again."), 401
        customer = account["name"]
        phone = account["phone"]

    items = data.get("items", [])
    payment_method = data.get("payment_method", "COD")
    if payment_method not in ("COD", "UPI"):
        return jsonify(ok=False, error="Invalid payment method."), 400

    if not customer or not phone or not address or not isinstance(items, list) or not items:
        return jsonify(ok=False, error="Please complete your name, phone, address and cart."), 400

    # Combine duplicate product IDs safely
    quantities = {}
    for item in items:
        try:
            pid, qty = int(item["id"]), int(item["qty"])
        except (KeyError, ValueError, TypeError):
            return jsonify(ok=False, error="Invalid cart item."), 400
        if pid <= 0 or qty <= 0 or qty > 99:
            return jsonify(ok=False, error="Invalid product quantity."), 400
        quantities[pid] = quantities.get(pid, 0) + qty

    total, lines, stock_items = 0, [], []

    with db() as con:
        for pid, qty in quantities.items():
            product = con.execute(
                "SELECT * FROM products WHERE id=? AND active=1", (pid,)
            ).fetchone()

            if product is None:
                return jsonify(ok=False, error="A product is unavailable. Please refresh your cart."), 400

            if product["stock"] < qty:
                return jsonify(ok=False, error=f'Only {product["stock"]} unit(s) of {product["name"]} are available.'), 400

            subtotal = product["price"] * qty
            total += subtotal
            lines.append(f'{product["name"]} x {qty} = ₹{subtotal:.2f}')
            stock_items.append({"id": pid, "qty": qty})

        # Deduct stock and save order in the same database transaction
        for item in stock_items:
            con.execute(
                "UPDATE products SET stock=stock-? WHERE id=?",
                (item["qty"], item["id"])
            )

        order_text = "\n".join(lines)
        cur = con.execute(
            """INSERT INTO orders(customer,phone,address,items,total,stock_items,customer_id,stock_restored,payment_method,payment_status)
               VALUES(?,?,?,?,?,?,?,0,?,'Pending')""",
            (customer, phone, address, order_text, total, json.dumps(stock_items), customer_id, payment_method)
        )
        order_id = cur.lastrowid

    from urllib.parse import quote, urlencode
    message = (f"Hello Vajra Super Market!\nOrder #{order_id}\n{order_text}\n"
               f"Total: ₹{total:.2f}\nName: {customer}\nPhone: {phone}\nAddress: {address}")
    wa_url = f"https://wa.me/{SHOP_WHATSAPP}?text={quote(message)}" if SHOP_WHATSAPP.isdigit() else ""

    upi_url = "upi://pay?" + urlencode({
        "pa": "9380312580-1@nyes",
        "pn": "Vajra Super Market",
        "am": f"{total:.2f}",
        "cu": "INR",
        "tn": f"Order {order_id}"
    }) if payment_method == "UPI" else ""

    return jsonify(ok=True, order_id=order_id, total=round(total, 2),
                   whatsapp_url=wa_url, upi_url=upi_url,
                   payment_method=payment_method)


@app.route("/order-payment-status", methods=["POST"])
def order_payment_status():
    data = request.get_json(silent=True) or {}
    try:
        order_id = int(data.get("order_id", 0))
    except (ValueError, TypeError):
        return jsonify(ok=False, error="Invalid order."), 400

    phone = str(data.get("phone", "")).strip()

    with db() as con:
        order = con.execute(
            """SELECT id, customer, total, status, payment_method,
                      payment_status, created_at
               FROM orders WHERE id=? AND phone=?""",
            (order_id, phone)
        ).fetchone()

    if order is None:
        return jsonify(ok=False, error="Order not found."), 404

    return jsonify(
        ok=True,
        order_id=order["id"],
        customer=order["customer"],
        total=round(order["total"], 2),
        status=order["status"],
        payment_method=order["payment_method"],
        payment_status=order["payment_status"],
        created_at=order["created_at"]
    )

def admin_required():
    return session.get("admin") is True

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Incorrect password.")
    return render_template("login.html")

@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/admin")
def admin():
    if not admin_required():
        return redirect(url_for("admin_login"))
    with db() as con:
        products = con.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
        orders = con.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    active_orders = [o for o in orders if o["status"] != "Cancelled"]
    cancelled_orders = [o for o in orders if o["status"] == "Cancelled"]
    stats = {
        "total_orders": len(orders),
        "new_orders": sum(o["status"] == "New" for o in orders),
        "delivered_orders": sum(o["status"] == "Delivered" for o in orders),
        "revenue": sum(o["total"] for o in orders if o["status"] == "Delivered")
    }
    return render_template("admin.html", products=products, orders=active_orders, cancelled_orders=cancelled_orders, stats=stats)

@app.route("/admin/stock")
def admin_stock():
    if not admin_required():
        return redirect(url_for("admin_login"))
    with db() as con:
        products = con.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    return render_template("stock.html", products=products)

@app.route("/admin/orders")
def admin_orders():
    if not admin_required():
        return redirect(url_for("admin_login"))
    with db() as con:
        orders = con.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    active_orders = [o for o in orders if o["status"] != "Cancelled"]
    cancelled_orders = [o for o in orders if o["status"] == "Cancelled"]
    return render_template("orders.html", orders=active_orders, cancelled_orders=cancelled_orders)

@app.route("/admin/product", methods=["POST"])
def add_product():
    if not admin_required():
        return redirect(url_for("admin_login"))

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()

    try:
        price = float(request.form.get("price", ""))
    except ValueError:
        price = -1

    try:
        stock = int(request.form.get("stock", "0"))
    except ValueError:
        stock = -1

    image = request.form.get("image", "").strip()
    uploaded = request.files.get("image_file")

    if uploaded and uploaded.filename:
        ext = uploaded.filename.rsplit(".", 1)[-1].lower() if "." in uploaded.filename else ""
        if ext not in ("jpg", "jpeg", "png", "webp"):
            flash("Please upload JPG, PNG or WEBP image.")
            return redirect(url_for("admin"))

        filename = secure_filename(uuid.uuid4().hex + "." + ext)
        uploaded.save(os.path.join(UPLOAD_FOLDER, filename))
        image = "uploads/" + filename

    if name and category and price >= 0 and stock >= 0:
        with db() as con:
            con.execute(
                "INSERT INTO products(name,category,price,image,stock) VALUES(?,?,?,?,?)",
                (name, category, price, image, stock)
            )

    return redirect(url_for("admin"))

@app.route("/admin/product/<int:pid>/edit", methods=["POST"])
def edit_product(pid):
    if not admin_required():
        return redirect(url_for("admin_login"))

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()

    try:
        price = float(request.form.get("price", ""))
    except ValueError:
        price = -1

    try:
        stock = int(request.form.get("stock", "0"))
    except ValueError:
        stock = -1

    if not name or not category or price < 0 or stock < 0:
        flash("Enter valid product details and stock quantity.")
        return redirect(url_for("admin"))

    with db() as con:
        product = con.execute(
            "SELECT image FROM products WHERE id=?", (pid,)
        ).fetchone()

        if product is None:
            flash("Product not found.")
            return redirect(url_for("admin"))

        image = product["image"] or ""
        image_url = request.form.get("image", "").strip()
        if image_url:
            image = image_url

        uploaded = request.files.get("image_file")
        if uploaded and uploaded.filename:
            ext = uploaded.filename.rsplit(".", 1)[-1].lower() if "." in uploaded.filename else ""
            if ext not in ("jpg", "jpeg", "png", "webp"):
                flash("Please upload JPG, PNG or WEBP image.")
                return redirect(url_for("admin"))

            filename = secure_filename(uuid.uuid4().hex + "." + ext)
            uploaded.save(os.path.join(UPLOAD_FOLDER, filename))
            image = "uploads/" + filename

        con.execute(
            "UPDATE products SET name=?, category=?, price=?, image=?, stock=? WHERE id=?",
            (name, category, price, image, stock, pid)
        )

    flash("Product updated successfully.")
    return redirect(url_for("admin"))

@app.route("/admin/product/<int:pid>/toggle", methods=["POST"])
def toggle_product(pid):
    if not admin_required(): return redirect(url_for("admin_login"))
    with db() as con: con.execute("UPDATE products SET active=1-active WHERE id=?", (pid,))
    return redirect(url_for("admin"))

@app.route("/admin/order/<int:oid>/status", methods=["POST"])
def order_status(oid):
    if not admin_required():
        return redirect(url_for("admin_login"))

    allowed = ("New", "Accepted", "Preparing", "Out for delivery", "Delivered", "Cancelled")
    status = request.form.get("status", "New")

    if status not in allowed:
        return redirect(url_for("admin"))

    with db() as con:
        order = con.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if order is None:
            return redirect(url_for("admin"))

        old_status = order["status"]
        restored = order["stock_restored"]

        # Restore stock exactly once when cancelling a new tracked order
        if status == "Cancelled" and old_status != "Cancelled" and not restored:
            try:
                stock_items = json.loads(order["stock_items"] or "[]")
            except (ValueError, TypeError):
                stock_items = []

            for item in stock_items:
                con.execute(
                    "UPDATE products SET stock=stock+? WHERE id=?",
                    (int(item["qty"]), int(item["id"]))
                )
            con.execute(
                "UPDATE orders SET status=?, stock_restored=1 WHERE id=?",
                (status, oid)
            )

        # If an order is reopened, deduct stock again if enough is available
        elif old_status == "Cancelled" and status != "Cancelled" and restored:
            try:
                stock_items = json.loads(order["stock_items"] or "[]")
            except (ValueError, TypeError):
                stock_items = []

            for item in stock_items:
                product = con.execute(
                    "SELECT stock FROM products WHERE id=?", (int(item["id"]),)
                ).fetchone()
                if product is None or product["stock"] < int(item["qty"]):
                    flash("Cannot reopen order: insufficient stock.")
                    return redirect(url_for("admin"))

            for item in stock_items:
                con.execute(
                    "UPDATE products SET stock=stock-? WHERE id=?",
                    (int(item["qty"]), int(item["id"]))
                )
            con.execute(
                "UPDATE orders SET status=?, stock_restored=0 WHERE id=?",
                (status, oid)
            )
        else:
            con.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))

    return redirect(url_for("admin"))


@app.route("/admin/order/<int:oid>/payment", methods=["POST"])
def order_payment(oid):
    if not admin_required():
        return redirect(url_for("admin_login"))

    payment_status = request.form.get("payment_status", "Pending")
    if payment_status not in ("Pending", "Paid"):
        return redirect(url_for("admin"))

    with db() as con:
        con.execute(
            "UPDATE orders SET payment_status=? WHERE id=?",
            (payment_status, oid)
        )
    return redirect(url_for("admin"))


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
