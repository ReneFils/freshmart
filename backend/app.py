import os
from flask import Flask, request, jsonify
import psycopg
from psycopg.rows import dict_row

app = Flask(__name__)
BRANCHES = (1, 2, 3)


def db():
    return psycopg.connect(host=os.environ.get('DB_HOST', 'db'),
                           dbname=os.environ.get('POSTGRES_DB', 'freshmart'),
                           user=os.environ.get('POSTGRES_USER', 'freshmart'),
                           password=os.environ['POSTGRES_PASSWORD'],
                           connect_timeout=5, row_factory=dict_row)


def sale_total(price, quantity):
    if type(price) is not int or price < 0 or type(quantity) is not int or quantity <= 0:
        raise ValueError('Price must be nonnegative and quantity must be a positive integer')
    return price * quantity


def branch_id(value):
    branch = int(value)
    if branch not in BRANCHES:
        raise ValueError('Choose branch 1, 2 or 3')
    return branch


@app.errorhandler(ValueError)
def invalid(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(psycopg.Error)
def database_error(error):
    app.logger.error('Database operation failed: %s', type(error).__name__)
    return jsonify(error='Database operation failed'), 503


@app.get('/health')
def health():
    with db() as conn:
        conn.execute('SELECT 1')
    return jsonify(status='healthy', database='connected')


@app.get('/api/products')
def products():
    branch = branch_id(request.args.get('branch', 1))
    with db() as conn:
        rows = conn.execute('SELECT id, name, price, stock FROM products WHERE branch=%s ORDER BY id', (branch,)).fetchall()
    return jsonify(rows)


@app.post('/api/products')
def add_product():
    data = request.get_json() or {}
    branch = branch_id(data.get('branch', 1))
    name, price, stock = str(data.get('name', '')).strip(), data.get('price'), data.get('stock')
    if not name or type(price) is not int or price <= 0 or type(stock) is not int or stock < 0:
        raise ValueError('Enter name, positive integer price and nonnegative integer stock')
    with db() as conn:
        row = conn.execute('INSERT INTO products(branch,name,price,stock) VALUES (%s,%s,%s,%s) RETURNING id', (branch,name,price,stock)).fetchone()
    return jsonify(row), 201


@app.post('/api/sales')
def sell():
    data = request.get_json() or {}
    branch = branch_id(data.get('branch', 1))
    product_id, qty = data.get('product_id'), data.get('quantity')
    customer = str(data.get('customer') or '').strip()
    if type(product_id) is not int or type(qty) is not int or qty <= 0:
        raise ValueError('Select a product and enter a positive integer quantity')
    with db() as conn:
        p = conn.execute('SELECT price,stock FROM products WHERE id=%s AND branch=%s FOR UPDATE', (product_id,branch)).fetchone()
        if not p:
            return jsonify(error='Product not found in this branch'), 404
        if p['stock'] < qty:
            return jsonify(error='Insufficient stock'), 409
        total = sale_total(p['price'], qty)
        conn.execute('UPDATE products SET stock=stock-%s WHERE id=%s', (qty, product_id))
        row = conn.execute('INSERT INTO sales(branch,product_id,quantity,total,customer) VALUES (%s,%s,%s,%s,%s) RETURNING id', (branch,product_id,qty,total,customer)).fetchone()
        if customer:
            conn.execute('INSERT INTO customers(name,points) VALUES (%s,%s) ON CONFLICT(name) DO UPDATE SET points=customers.points+EXCLUDED.points', (customer,total//1000))
    return jsonify(id=row['id'], total=total, points=total//1000 if customer else 0), 201


@app.get('/api/orders')
def orders():
    branch = branch_id(request.args.get('branch', 1))
    with db() as conn:
        rows = conn.execute('SELECT id,supplier,product,quantity,status FROM supplier_orders WHERE branch=%s ORDER BY id DESC', (branch,)).fetchall()
    return jsonify(rows)


@app.post('/api/orders')
def add_order():
    data = request.get_json() or {}
    branch = branch_id(data.get('branch', 1))
    supplier, product, qty = str(data.get('supplier','')).strip(), str(data.get('product','')).strip(), data.get('quantity')
    if not supplier or not product or type(qty) is not int or qty <= 0:
        raise ValueError('Enter supplier, product and positive integer quantity')
    with db() as conn:
        row = conn.execute('INSERT INTO supplier_orders(branch,supplier,product,quantity) VALUES (%s,%s,%s,%s) RETURNING id', (branch,supplier,product,qty)).fetchone()
    return jsonify(row), 201


@app.get('/api/customers')
def customers():
    with db() as conn:
        rows = conn.execute('SELECT name,points FROM customers ORDER BY points DESC,name').fetchall()
    return jsonify(rows)


@app.get('/api/report')
def report():
    branch = branch_id(request.args.get('branch', 1))
    with db() as conn:
        row = conn.execute("SELECT count(*) AS transactions, COALESCE(sum(total),0) AS revenue, COALESCE(sum(quantity),0) AS units FROM sales WHERE branch=%s AND (sold_at AT TIME ZONE 'Africa/Kigali')::date=(now() AT TIME ZONE 'Africa/Kigali')::date", (branch,)).fetchone()
    return jsonify({k:int(v) for k,v in row.items()})
