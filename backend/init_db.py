import time
import psycopg
from app import db


def initialize():
    # Serialize schema creation when multiple Kubernetes replicas start together.
    with db() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(20261213)')
        conn.execute('''CREATE TABLE IF NOT EXISTS products (
            id serial PRIMARY KEY, branch integer NOT NULL CHECK (branch BETWEEN 1 AND 3),
            name text NOT NULL, price integer NOT NULL CHECK (price>0),
            stock integer NOT NULL CHECK (stock>=0))''')
        conn.execute('''CREATE TABLE IF NOT EXISTS sales (
            id serial PRIMARY KEY, branch integer NOT NULL, product_id integer REFERENCES products(id),
            quantity integer NOT NULL CHECK (quantity>0), total bigint NOT NULL,
            customer text, sold_at timestamptz DEFAULT now())''')
        conn.execute('''CREATE TABLE IF NOT EXISTS customers (name text PRIMARY KEY, points bigint NOT NULL DEFAULT 0)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS supplier_orders (
            id serial PRIMARY KEY, branch integer NOT NULL, supplier text NOT NULL,
            product text NOT NULL, quantity integer NOT NULL, status text DEFAULT 'Pending')''')
        conn.execute('CREATE TABLE IF NOT EXISTS setup_marker (id integer PRIMARY KEY)')
        if conn.execute('INSERT INTO setup_marker VALUES (1) ON CONFLICT DO NOTHING RETURNING id').fetchone():
            for branch in (1,2,3):
                for name,price,stock in [('Rice 1kg',1800,50),('Milk 1L',1200,40),('Bread',1000,35),('Cooking oil 1L',2500,30)]:
                    conn.execute('INSERT INTO products(branch,name,price,stock) VALUES (%s,%s,%s,%s)', (branch,name,price,stock))


if __name__ == '__main__':
    for attempt in range(30):
        try:
            initialize()
            print('Database initialized', flush=True)
            break
        except psycopg.OperationalError:
            if attempt == 29:
                raise
            time.sleep(2)
