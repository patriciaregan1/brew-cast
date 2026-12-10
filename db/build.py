"""Builds db/database.duckdb from the CSV files in db/data/.

Run with: uv run python db/build.py
"""

from pathlib import Path

import duckdb
import polars as pl

DB_DIR = Path(__file__).parent
DATA_DIR = DB_DIR / "data"
DB_FILE = DB_DIR / "database.duckdb"

DB_FILE.unlink(missing_ok=True)

members_rows = pl.read_csv(DATA_DIR / "members.csv", null_values=[""])
products_rows = pl.read_csv(DATA_DIR / "products.csv")
options_rows = pl.read_csv(DATA_DIR / "options.csv")
orders_rows = pl.read_csv(DATA_DIR / "orders.csv", null_values=[""])
order_lines_rows = pl.read_csv(DATA_DIR / "order_lines.csv")
line_options_rows = pl.read_csv(DATA_DIR / "line_options.csv")
payments_rows = pl.read_csv(DATA_DIR / "payments.csv")
daily_weather_rows = pl.read_csv(DATA_DIR / "daily_weather.csv", try_parse_dates=True)

with duckdb.connect(DB_FILE) as con:
    con.execute("""
        CREATE TABLE members (
            member_id INTEGER PRIMARY KEY,
            first_name VARCHAR NOT NULL,
            mobile_number VARCHAR NOT NULL UNIQUE,
            email VARCHAR,
            join_date DATE NOT NULL,
            points_balance INTEGER NOT NULL DEFAULT 0 CHECK (points_balance >= 0)
        )
    """)
    con.execute("""
        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            name VARCHAR NOT NULL,
            category VARCHAR NOT NULL CHECK (category IN ('coffee', 'tea', 'food', 'other')),
            price DECIMAL(10,2) NOT NULL CHECK (price >= 0),
            cost DECIMAL(10,2) NOT NULL CHECK (cost >= 0),
            is_available BOOLEAN NOT NULL DEFAULT TRUE,
            CHECK (price >= cost)
        )
    """)
    con.execute("""
        CREATE TABLE options (
            option_id INTEGER PRIMARY KEY,
            name VARCHAR NOT NULL,
            price DECIMAL(10,2) NOT NULL CHECK (price >= 0),
            cost DECIMAL(10,2) NOT NULL CHECK (cost >= 0)
        )
    """)
    con.execute("""
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            ordered_at TIMESTAMP NOT NULL,
            member_id INTEGER REFERENCES members(member_id),
            channel VARCHAR NOT NULL CHECK (channel IN ('counter', 'app'))
        )
    """)
    con.execute("""
        CREATE TABLE order_lines (
            line_id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL REFERENCES orders(order_id),
            product_id INTEGER NOT NULL REFERENCES products(product_id),
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            price_charged DECIMAL(10,2) NOT NULL CHECK (price_charged >= 0)
        )
    """)
    con.execute("""
        CREATE TABLE line_options (
            line_id INTEGER NOT NULL REFERENCES order_lines(line_id),
            option_id INTEGER NOT NULL REFERENCES options(option_id),
            price_charged DECIMAL(10,2) NOT NULL CHECK (price_charged >= 0),
            PRIMARY KEY (line_id, option_id)
        )
    """)
    con.execute("""
        CREATE TABLE payments (
            payment_id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL REFERENCES orders(order_id),
            method VARCHAR NOT NULL CHECK (method IN ('cash', 'card', 'app', 'points')),
            amount DECIMAL(10,2) NOT NULL CHECK (amount > 0)
        )
    """)
    con.execute("""
        CREATE TABLE daily_weather (
            date DATE PRIMARY KEY,
            high_temp_f DECIMAL(5,1) NOT NULL,
            precipitation_mm DECIMAL(6,1) NOT NULL CHECK (precipitation_mm >= 0),
            snowfall_cm DECIMAL(6,1) NOT NULL CHECK (snowfall_cm >= 0)
        )
    """)

    # members and products load first: orders and order_lines reference them
    con.execute("INSERT INTO members SELECT * FROM members_rows")
    con.execute("INSERT INTO products SELECT * FROM products_rows")
    con.execute("INSERT INTO options SELECT * FROM options_rows")
    con.execute("INSERT INTO orders SELECT * FROM orders_rows")
    con.execute("INSERT INTO order_lines SELECT * FROM order_lines_rows")
    con.execute("INSERT INTO line_options SELECT * FROM line_options_rows")
    con.execute("INSERT INTO payments SELECT * FROM payments_rows")
    con.execute("INSERT INTO daily_weather SELECT * FROM daily_weather_rows")

print(f"built {DB_FILE.name}")
