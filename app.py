import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import duckdb

    return duckdb, mo


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    brew - cast : A prep planner for Babson Bean Café: type tomorrow's weather, see what sold on days like it.
    """)
    return


@app.cell
def _(mo):
    # the database is built by db/build.py and opened read-only from here
    database = mo.notebook_dir() / "db" / "database.duckdb"
    return (database,)


@app.cell
def _(database, duckdb):
    def ask(sql, params=None):
        with duckdb.connect(database, read_only=True) as con:
            return con.sql(sql, params=params).pl()

    return (ask,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The join

    `matching_days` finds the days in `daily_weather` with a high temperature in the
    chosen range, the chosen weekday, and the chosen weather type (dry, rain or
    snow, from `precipitation_mm` and `snowfall_cm`). It joins to `orders` on the
    date, then to `order_lines` and `products`, to compare each item's average
    units per day on those days against its average on every day.

    The temperature range, weekday and weather type below are placeholders; the
    AI step will fill them in from the manager's sentence.
    """)
    return


@app.cell
def _(ask):
    _sql = """
        WITH matching_days AS (
            SELECT date
            FROM daily_weather
            WHERE high_temp_f BETWEEN ? AND ?
              AND dayofweek(date) = ?
              AND (
                    (? = 'dry' AND precipitation_mm = 0 AND snowfall_cm = 0)
                 OR (? = 'rain' AND precipitation_mm > 0 AND snowfall_cm = 0)
                 OR (? = 'snow' AND snowfall_cm > 0)
              )
        ),
        matching_sales AS (
            SELECT p.name,
                   SUM(ol.quantity) AS units,
                   COUNT(DISTINCT CAST(o.ordered_at AS DATE)) AS days
            FROM matching_days m
            JOIN orders o ON CAST(o.ordered_at AS DATE) = m.date
            JOIN order_lines ol ON ol.order_id = o.order_id
            JOIN products p ON p.product_id = ol.product_id
            GROUP BY p.name
        ),
        all_sales AS (
            SELECT p.name,
                   SUM(ol.quantity) AS units,
                   COUNT(DISTINCT CAST(o.ordered_at AS DATE)) AS days
            FROM orders o
            JOIN order_lines ol ON ol.order_id = o.order_id
            JOIN products p ON p.product_id = ol.product_id
            GROUP BY p.name
        )
        SELECT a.name,
               round(m.units * 1.0 / NULLIF(m.days, 0), 2) AS avg_units_matching_days,
               round(a.units * 1.0 / NULLIF(a.days, 0), 2) AS avg_units_all_days,
               COALESCE(m.days, 0) AS matching_days_count
        FROM all_sales a
        LEFT JOIN matching_sales m ON m.name = a.name
        ORDER BY avg_units_matching_days DESC NULLS LAST
    """
    # placeholder values: high 20-45°F, Tuesday (dayofweek=2), snow
    _params = [20, 45, 2, "snow", "snow", "snow"]
    sales_by_weather = ask(_sql, params=_params)
    sales_by_weather
    return (sales_by_weather,)


if __name__ == "__main__":
    app.run()
