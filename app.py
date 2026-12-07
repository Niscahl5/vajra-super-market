import os, sqlite3, json
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
import uuid

import math

# Initial Soraba delivery centre (approximate town reference).
SORABA_LAT = 14.38140
SORABA_LON = 75.09440
DELIVERY_RADIUS_KM = 5.0

def soraba_delivery_distance(lat, lon):
    earth_radius = 6371.0
    lat1, lon1 = math.radians(SORABA_LAT), math.radians(SORABA_LON)
    lat2, lon2 = math.radians(lat), math.radians(lon)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return earth_radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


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

        con.execute("""CREATE TABLE IF NOT EXISTS customer_addresses(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            label TEXT NOT NULL DEFAULT 'Home',
            recipient_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address_line TEXT NOT NULL,
            landmark TEXT DEFAULT '',
            city TEXT NOT NULL,
            pincode TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            is_default INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")

        # Home page banner management
        con.execute("""CREATE TABLE IF NOT EXISTS home_banners(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL DEFAULT '',
            subtitle TEXT DEFAULT '',
            image TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")

        # Home page product sections
        product_columns = [r["name"] for r in con.execute("PRAGMA table_info(products)")]
        if "featured" not in product_columns:
            con.execute("ALTER TABLE products ADD COLUMN featured INTEGER NOT NULL DEFAULT 0")
        if "value_pick" not in product_columns:
            con.execute("ALTER TABLE products ADD COLUMN value_pick INTEGER NOT NULL DEFAULT 0")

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

        if "latitude" not in order_columns:
            con.execute("ALTER TABLE orders ADD COLUMN latitude REAL")
        if "longitude" not in order_columns:
            con.execute("ALTER TABLE orders ADD COLUMN longitude REAL")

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


@app.route("/customer/profile", methods=["GET", "POST"])
def customer_profile():
    customer_id = session.get("customer_id")
    if not customer_id:
        return redirect(url_for("customer_login"))

    with db() as con:
        customer = con.execute(
            "SELECT name, phone FROM customers WHERE id=?",
            (customer_id,)
        ).fetchone()

    if not customer:
        session.clear()
        return redirect(url_for("customer_login"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = "".join(
            c for c in request.form.get("phone", "") if c.isdigit()
        )

        if not name or len(name) > 80:
            flash("Enter a valid name (maximum 80 characters).")
        elif len(phone) != 10 or not phone.startswith(("6", "7", "8", "9")):
            flash("Enter a valid 10-digit Indian mobile number.")
        else:
            try:
                with db() as con:
                    con.execute(
                        "UPDATE customers SET name=?, phone=? WHERE id=?",
                        (name, phone, customer_id)
                    )

                session["customer_name"] = name
                session["customer_phone"] = phone
                flash("Your profile has been updated successfully.")
                return redirect(url_for("customer_account"))

            except sqlite3.IntegrityError:
                flash("This mobile number is already registered.")

    return render_template("customer_profile.html", customer=customer)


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


@app.route("/customer/order/<int:oid>/cancel", methods=["POST"])
def customer_cancel_order(oid):
    customer_id = session.get("customer_id")
    if not customer_id:
        return jsonify(ok=False, error="Please log in."), 401

    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        order = con.execute(
            "SELECT * FROM orders WHERE id=? AND customer_id=?",
            (oid, customer_id)
        ).fetchone()

        if order is None:
            return jsonify(ok=False, error="Order not found."), 404

        if order["status"] not in ("New", "Accepted"):
            return jsonify(
                ok=False,
                error="This order can no longer be cancelled. Please contact the shop."
            ), 400

        if not order["stock_restored"]:
            try:
                stock_items = json.loads(order["stock_items"] or "[]")
                for item in stock_items:
                    con.execute(
                        "UPDATE products SET stock=stock+? WHERE id=?",
                        (int(item["qty"]), int(item["id"]))
                    )
            except (ValueError, TypeError, KeyError):
                return jsonify(ok=False, error="Could not restore order stock."), 500

        con.execute(
            "UPDATE orders SET status='Cancelled', stock_restored=1 WHERE id=?",
            (oid,)
        )

    return jsonify(ok=True, message="Your order has been cancelled.")


@app.route("/customer/account")
def customer_account():
    if not session.get("customer_id"):
        return redirect(url_for("customer_login"))
    return render_template("customer_account.html")



@app.route("/customer/addresses", methods=["GET", "POST"])
def customer_addresses():
    customer_id = session.get("customer_id")
    if not customer_id:
        return redirect(url_for("customer_login"))

    if request.method == "POST":
        address_id = request.form.get("address_id", "").strip()
        label = request.form.get("label", "Home").strip()[:30] or "Home"
        recipient = request.form.get("recipient_name", "").strip()
        phone = "".join(c for c in request.form.get("phone", "") if c.isdigit())
        address_line = request.form.get("address_line", "").strip()
        landmark = request.form.get("landmark", "").strip()
        city = request.form.get("city", "").strip()
        pincode = request.form.get("pincode", "").strip()

        try:
            latitude = float(request.form["latitude"]) if request.form.get("latitude") else None
            longitude = float(request.form["longitude"]) if request.form.get("longitude") else None
            if latitude is not None and not -90 <= latitude <= 90:
                raise ValueError
            if longitude is not None and not -180 <= longitude <= 180:
                raise ValueError
            if (latitude is None) != (longitude is None):
                raise ValueError
        except (ValueError, TypeError):
            flash("Invalid GPS location. Please select your location again.")
            return redirect(url_for("customer_addresses"))

        if not all([recipient, address_line, city, pincode]):
            flash("Please fill in all required address fields.")
            return redirect(url_for("customer_addresses"))
        if len(phone) != 10 or not phone.startswith(("6", "7", "8", "9")):
            flash("Enter a valid 10-digit mobile number.")
            return redirect(url_for("customer_addresses"))
        if not pincode.isdigit() or len(pincode) != 6:
            flash("Enter a valid 6-digit PIN code.")
            return redirect(url_for("customer_addresses"))

        with db() as con:
            if address_id:
                result = con.execute(
                    """UPDATE customer_addresses
                       SET label=?, recipient_name=?, phone=?, address_line=?,
                           landmark=?, city=?, pincode=?, latitude=?, longitude=?
                       WHERE id=? AND customer_id=?""",
                    (label, recipient, phone, address_line, landmark, city,
                     pincode, latitude, longitude, address_id, customer_id)
                )
                if result.rowcount == 0:
                    flash("Address not found.")
                else:
                    flash("Address updated successfully.")
            else:
                con.execute(
                    """INSERT INTO customer_addresses
                       (customer_id, label, recipient_name, phone, address_line,
                        landmark, city, pincode, latitude, longitude)
                       VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (customer_id, label, recipient, phone, address_line,
                     landmark, city, pincode, latitude, longitude)
                )
                flash("Address saved successfully.")

        return redirect(url_for("customer_addresses"))

    with db() as con:
        addresses = con.execute(
            """SELECT * FROM customer_addresses
               WHERE customer_id=? ORDER BY is_default DESC, id DESC""",
            (customer_id,)
        ).fetchall()

    return render_template("customer_addresses.html", addresses=addresses)


@app.route("/customer/address/<int:address_id>/delete", methods=["POST"])
def customer_delete_address(address_id):
    customer_id = session.get("customer_id")
    if not customer_id:
        return redirect(url_for("customer_login"))

    with db() as con:
        con.execute(
            "DELETE FROM customer_addresses WHERE id=? AND customer_id=?",
            (address_id, customer_id)
        )
    flash("Address deleted.")
    return redirect(url_for("customer_addresses"))


@app.route("/customer/address/<int:address_id>/default", methods=["POST"])
def customer_default_address(address_id):
    customer_id = session.get("customer_id")
    if not customer_id:
        return redirect(url_for("customer_login"))

    with db() as con:
        exists = con.execute(
            "SELECT id FROM customer_addresses WHERE id=? AND customer_id=?",
            (address_id, customer_id)
        ).fetchone()
        if exists:
            con.execute(
                "UPDATE customer_addresses SET is_default=0 WHERE customer_id=?",
                (customer_id,)
            )
            con.execute(
                "UPDATE customer_addresses SET is_default=1 WHERE id=? AND customer_id=?",
                (address_id, customer_id)
            )
            flash("Default delivery address updated.")
        else:
            flash("Address not found.")

    return redirect(url_for("customer_addresses"))


@app.route("/customer/address-list")
def customer_address_list():
    customer_id = session.get("customer_id")
    if not customer_id:
        return jsonify(ok=False, error="Please log in."), 401

    with db() as con:
        rows = con.execute(
            """SELECT id, label, recipient_name, phone, address_line,
                      landmark, city, pincode, latitude, longitude, is_default
               FROM customer_addresses
               WHERE customer_id=?
               ORDER BY is_default DESC, id DESC""",
            (customer_id,)
        ).fetchall()

    return jsonify(ok=True, addresses=[dict(row) for row in rows])


@app.route("/customer/my-orders")
def customer_my_orders():
    if not session.get("customer_id"):
        flash("Please log in to view your orders.")
        return redirect(url_for("customer_login"))

    whatsapp_url = (
        f"https://wa.me/{SHOP_WHATSAPP}"
        if SHOP_WHATSAPP else ""
    )
    return render_template(
        "customer_orders.html",
        whatsapp_url=whatsapp_url
    )


@app.route("/customer/orders")
def customer_orders():
    customer_id = session.get("customer_id")
    if not customer_id:
        return jsonify(ok=False, error="Please log in."), 401

    with db() as con:
        rows = con.execute(
            """SELECT id, customer, phone, address, items, total, status,
                      payment_method, payment_status, created_at,
                      latitude, longitude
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
        products = con.execute(
            "SELECT * FROM products WHERE active=1 ORDER BY category,name"
        ).fetchall()

        banners = con.execute(
            "SELECT * FROM home_banners WHERE active=1 ORDER BY id DESC"
        ).fetchall()

        featured_products = con.execute(
            "SELECT * FROM products WHERE active=1 AND featured=1 ORDER BY name"
        ).fetchall()

        value_products = con.execute(
            "SELECT * FROM products WHERE active=1 AND value_pick=1 ORDER BY name"
        ).fetchall()

    return render_template(
        "index.html",
        products=products,
        banners=banners,
        featured_products=featured_products,
        value_products=value_products,
        active_section="home"
    )



@app.route("/categories")
def categories_page():
    with db() as con:
        products = con.execute(
            "SELECT * FROM products WHERE active=1 ORDER BY category,name"
        ).fetchall()
    return render_template("index.html", products=products, active_section="categories")


@app.route("/cart")
def cart_page():
    with db() as con:
        products = con.execute(
            "SELECT * FROM products WHERE active=1 ORDER BY category,name"
        ).fetchall()
    return render_template("index.html", products=products, active_section="cart")


@app.route("/offers")
def offers_page():
    with db() as con:
        products = con.execute(
            "SELECT * FROM products WHERE active=1 ORDER BY category,name"
        ).fetchall()
    return render_template("index.html", products=products, active_section="offers")



@app.route("/explore")
def explore_page():
    with db() as con:
        products = con.execute(
            "SELECT * FROM products WHERE active=1 ORDER BY category,name"
        ).fetchall()
    return render_template(
        "index.html", products=products, active_section="explore"
    )


@app.route("/featured")
def featured_page():
    with db() as con:
        products = con.execute(
            "SELECT * FROM products WHERE active=1 AND featured=1 ORDER BY name"
        ).fetchall()
    return render_template(
        "index.html", products=products, active_section="featured"
    )


@app.route("/value-picks")
def value_picks_page():
    with db() as con:
        products = con.execute(
            "SELECT * FROM products WHERE active=1 AND value_pick=1 ORDER BY name"
        ).fetchall()
    return render_template(
        "index.html", products=products, active_section="value_picks"
    )


@app.route("/buy-again")
def buy_again_page():
    customer_id = session.get("customer_id")
    if not customer_id:
        return redirect(url_for("customer_login"))

    product_ids = []
    with db() as con:
        orders = con.execute(
            "SELECT stock_items FROM orders WHERE customer_id=? ORDER BY id DESC LIMIT 50",
            (customer_id,)
        ).fetchall()

        for order in orders:
            try:
                items = json.loads(order["stock_items"] or "[]")
                for item in items:
                    pid = int(item["id"])
                    if pid not in product_ids:
                        product_ids.append(pid)
            except (ValueError, TypeError, KeyError):
                continue

        products = []
        if product_ids:
            placeholders = ",".join("?" for _ in product_ids)
            products = con.execute(
                f"SELECT * FROM products WHERE active=1 AND stock>0 AND id IN ({placeholders}) ORDER BY category,name",
                product_ids
            ).fetchall()

    return render_template(
        "index.html", products=products, active_section="buy_again"
    )


@app.route("/place-order", methods=["POST"])
def place_order():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(ok=False, error="Invalid order details."), 400

    customer_id = session.get("customer_id")
    if not customer_id:
        return jsonify(ok=False, error="Please log in to place an order."), 401

    # Verify the logged-in customer.
    with db() as con:
        account = con.execute(
            "SELECT id, name, phone FROM customers WHERE id=?",
            (customer_id,)
        ).fetchone()

    if account is None:
        session.pop("customer_id", None)
        session.pop("customer_name", None)
        session.pop("customer_phone", None)
        return jsonify(ok=False, error="Please log in again."), 401

    customer = str(data.get("customer") or account["name"]).strip()
    phone = str(data.get("phone") or account["phone"]).strip()
    address = str(data.get("address") or "").strip()

    # If a saved address is selected, verify ownership and use database details.
    address_id = str(data.get("address_id") or "").strip()
    if address_id:
        try:
            saved_id = int(address_id)
        except ValueError:
            return jsonify(ok=False, error="Invalid saved address."), 400

        with db() as con:
            saved = con.execute(
                """SELECT * FROM customer_addresses
                   WHERE id=? AND customer_id=?""",
                (saved_id, customer_id)
            ).fetchone()

        if saved is None:
            return jsonify(ok=False, error="Saved address not found. Please select again."), 404

        customer = saved["recipient_name"]
        phone = saved["phone"]
        address = ", ".join(
            part for part in [
                saved["address_line"], saved["landmark"],
                saved["city"], saved["pincode"]
            ] if part
        )

        # Prefer the verified GPS coordinates stored with this address.
        saved_lat = saved["latitude"]
        saved_lon = saved["longitude"]
    else:
        saved_lat = saved_lon = None

    phone = "".join(c for c in phone if c.isdigit())

    if (not customer or len(customer) > 80 or
        len(phone) != 10 or not phone.startswith(("6", "7", "8", "9")) or
        not address or len(address) > 1000):
        return jsonify(ok=False, error="Please enter valid delivery contact details and address."), 400

    try:
        if saved_lat is not None and saved_lon is not None:
            latitude = float(saved_lat)
            longitude = float(saved_lon)
        else:
            latitude = float(data["latitude"]) if data.get("latitude") not in (None, "") else None
            longitude = float(data["longitude"]) if data.get("longitude") not in (None, "") else None

        if latitude is not None and not -90 <= latitude <= 90:
            raise ValueError
        if longitude is not None and not -180 <= longitude <= 180:
            raise ValueError
        if (latitude is None) != (longitude is None):
            raise ValueError
    except (ValueError, TypeError, KeyError):
        return jsonify(ok=False, error="Invalid delivery location. Please select your location again."), 400

    if latitude is None or longitude is None:
        return jsonify(ok=False, error="Please share your GPS location to check whether delivery is available in your area."), 400

    distance = soraba_delivery_distance(latitude, longitude)
    if distance > DELIVERY_RADIUS_KM:
        return jsonify(
            ok=False,
            error="Sorry! Vajra Super Market delivers only within 5 km of Soraba town centre."
        ), 400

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
            """INSERT INTO orders(customer,phone,address,items,total,stock_items,customer_id,stock_restored,payment_method,payment_status,latitude,longitude)
               VALUES(?,?,?,?,?,?,?,0,?,'Pending',?,?)""",
            (customer, phone, address, order_text, total, json.dumps(stock_items), customer_id, payment_method, latitude, longitude)
        )
        order_id = cur.lastrowid

    from urllib.parse import quote, urlencode
    maps_link = (
        f"https://www.google.com/maps?q={latitude},{longitude}"
        if latitude is not None and longitude is not None else "GPS location not shared"
    )
    message = (f"Hello Vajra Super Market!\nOrder #{order_id}\n{order_text}\n"
               f"Total: ₹{total:.2f}\nName: {customer}\nPhone: {phone}\n"
               f"Address: {address}\nDelivery location: {maps_link}")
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
        category_counts = con.execute("""
            WITH categories(category) AS (
                VALUES
                ('Grocery & Kitchen'),
                ('Snacks & Drinks'),
                ('Fashion & Lifestyle'),
                ('Beauty & Personal Care'),
                ('Household Essentials'),
                ('Hobbies & Interests'),
                ('Skin Care'),
                ('Automotive Needs'),
                ('Instant Foods'),
                ('Tea, Coffee & More')
            )
            SELECT categories.category,
                   COUNT(products.id) AS product_count
            FROM categories
            LEFT JOIN products
                ON products.category = categories.category
            GROUP BY categories.category
            ORDER BY categories.category
        """).fetchall()
    active_orders = [o for o in orders if o["status"] != "Cancelled"]
    cancelled_orders = [o for o in orders if o["status"] == "Cancelled"]
    stats = {
        "total_orders": len(orders),
        "new_orders": sum(o["status"] == "New" for o in orders),
        "delivered_orders": sum(o["status"] == "Delivered" for o in orders),
        "revenue": sum(o["total"] for o in orders if o["status"] == "Delivered")
    }
    return render_template(
        "admin.html",
        products=products,
        orders=active_orders,
        cancelled_orders=cancelled_orders,
        stats=stats,
        category_counts=category_counts
    )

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


@app.route("/admin/home")
def admin_home_management():
    if not admin_required():
        return redirect(url_for("admin_login"))

    with db() as con:
        banners = con.execute(
            "SELECT * FROM home_banners ORDER BY id DESC"
        ).fetchall()
        products = con.execute(
            "SELECT * FROM products ORDER BY category, name"
        ).fetchall()

    return render_template(
        "admin_home.html",
        banners=banners,
        products=products
    )


@app.route("/admin/banner", methods=["POST"])
def admin_add_banner():
    if not admin_required():
        return redirect(url_for("admin_login"))

    title = request.form.get("title", "").strip()[:100]
    subtitle = request.form.get("subtitle", "").strip()[:200]
    uploaded = request.files.get("image_file")

    if not uploaded or not uploaded.filename:
        flash("Please select a banner image.")
        return redirect(url_for("admin_home_management"))

    ext = uploaded.filename.rsplit(".", 1)[-1].lower() if "." in uploaded.filename else ""
    if ext not in ("jpg", "jpeg", "png", "webp"):
        flash("Banner must be JPG, PNG or WEBP.")
        return redirect(url_for("admin_home_management"))

    filename = secure_filename(uuid.uuid4().hex + "." + ext)
    uploaded.save(os.path.join(UPLOAD_FOLDER, filename))

    with db() as con:
        con.execute(
            "INSERT INTO home_banners(title, subtitle, image) VALUES(?,?,?)",
            (title, subtitle, "uploads/" + filename)
        )

    flash("Home page banner added.")
    return redirect(url_for("admin_home_management"))


@app.route("/admin/banner/<int:banner_id>/edit", methods=["POST"])
def admin_edit_banner(banner_id):
    if not admin_required():
        return redirect(url_for("admin_login"))

    title = request.form.get("title", "").strip()[:100]
    subtitle = request.form.get("subtitle", "").strip()[:200]
    uploaded = request.files.get("image_file")

    with db() as con:
        banner = con.execute(
            "SELECT * FROM home_banners WHERE id=?", (banner_id,)
        ).fetchone()

        if banner is None:
            flash("Banner not found.")
            return redirect(url_for("admin_home_management"))

        image = banner["image"]

        if uploaded and uploaded.filename:
            ext = uploaded.filename.rsplit(".", 1)[-1].lower() if "." in uploaded.filename else ""
            if ext not in ("jpg", "jpeg", "png", "webp"):
                flash("Banner must be JPG, PNG or WEBP.")
                return redirect(url_for("admin_home_management"))

            filename = secure_filename(uuid.uuid4().hex + "." + ext)
            uploaded.save(os.path.join(UPLOAD_FOLDER, filename))
            image = "uploads/" + filename

        con.execute(
            "UPDATE home_banners SET title=?, subtitle=?, image=? WHERE id=?",
            (title, subtitle, image, banner_id)
        )

        if image != banner["image"] and (banner["image"] or "").startswith("uploads/"):
            old_path = os.path.join(UPLOAD_FOLDER, os.path.basename(banner["image"]))
            if os.path.isfile(old_path):
                os.remove(old_path)

    flash("Banner updated successfully.")
    return redirect(url_for("admin_home_management"))


@app.route("/admin/banner/<int:banner_id>/toggle", methods=["POST"])
def admin_toggle_banner(banner_id):
    if not admin_required():
        return redirect(url_for("admin_login"))

    with db() as con:
        con.execute(
            "UPDATE home_banners SET active=1-active WHERE id=?",
            (banner_id,)
        )

    return redirect(url_for("admin_home_management"))


@app.route("/admin/banner/<int:banner_id>/delete", methods=["POST"])
def admin_delete_banner(banner_id):
    if not admin_required():
        return redirect(url_for("admin_login"))

    with db() as con:
        banner = con.execute(
            "SELECT image FROM home_banners WHERE id=?",
            (banner_id,)
        ).fetchone()

        if banner:
            image = banner["image"] or ""
            if image.startswith("uploads/"):
                filename = os.path.basename(image)
                path = os.path.join(UPLOAD_FOLDER, filename)
                if os.path.isfile(path):
                    os.remove(path)

            con.execute("DELETE FROM home_banners WHERE id=?", (banner_id,))

    flash("Banner deleted.")
    return redirect(url_for("admin_home_management"))


@app.route("/admin/home/product/<int:pid>", methods=["POST"])
def admin_home_product_section(pid):
    if not admin_required():
        return redirect(url_for("admin_login"))

    section = request.form.get("section", "")
    value = request.form.get("value", "0")

    if section not in ("featured", "value_pick") or value not in ("0", "1"):
        flash("Invalid product section setting.")
        return redirect(url_for("admin_home_management"))

    with db() as con:
        con.execute(
            f"UPDATE products SET {section}=? WHERE id=?",
            (int(value), pid)
        )

    flash("Home page product selection updated.")
    return redirect(url_for("admin_home_management"))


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
            return redirect(url_for("admin_stock", category=request.form.get("return_category", "").strip()))

        filename = secure_filename(uuid.uuid4().hex + "." + ext)
        uploaded.save(os.path.join(UPLOAD_FOLDER, filename))
        image = "uploads/" + filename

    if name and category and price >= 0 and stock >= 0:
        with db() as con:
            con.execute(
                "INSERT INTO products(name,category,price,image,stock) VALUES(?,?,?,?,?)",
                (name, category, price, image, stock)
            )

    return redirect(url_for("admin_stock", category=request.form.get("return_category", "").strip()))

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
        return redirect(url_for("admin_stock", category=request.form.get("return_category", "").strip()))

    with db() as con:
        product = con.execute(
            "SELECT image FROM products WHERE id=?", (pid,)
        ).fetchone()

        if product is None:
            flash("Product not found.")
            return redirect(url_for("admin_stock", category=request.form.get("return_category", "").strip()))

        image = product["image"] or ""
        image_url = request.form.get("image", "").strip()
        if image_url:
            image = image_url

        uploaded = request.files.get("image_file")
        if uploaded and uploaded.filename:
            ext = uploaded.filename.rsplit(".", 1)[-1].lower() if "." in uploaded.filename else ""
            if ext not in ("jpg", "jpeg", "png", "webp"):
                flash("Please upload JPG, PNG or WEBP image.")
                return redirect(url_for("admin_stock", category=request.form.get("return_category", "").strip()))

            filename = secure_filename(uuid.uuid4().hex + "." + ext)
            uploaded.save(os.path.join(UPLOAD_FOLDER, filename))
            image = "uploads/" + filename

        con.execute(
            "UPDATE products SET name=?, category=?, price=?, image=?, stock=? WHERE id=?",
            (name, category, price, image, stock, pid)
        )

    flash("Product updated successfully.")
    return redirect(url_for("admin_stock", category=request.form.get("return_category", "").strip()))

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
