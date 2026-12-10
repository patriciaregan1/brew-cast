import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium", css_file="styles.css")


@app.cell
def _():
    import altair as alt
    import duckdb
    import marimo as mo
    import polars as pl

    return alt, duckdb, mo, pl


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Brew Cast
    A prep planner for Babson Bean Café: type tomorrow's weather, see what sold on days like it.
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
    # dev notes, not shown once deployed: see README for the join explanation
    mo.md(r"""
    ## The join

    `matching_days` finds the days in `daily_weather` with a high temperature in the
    chosen range, the chosen weekday, and the chosen weather type (dry, rain or
    snow, from `precipitation_mm` and `snowfall_cm`). It joins to `orders` on the
    date, then to `order_lines` and `products`, to compare each item's average
    units per day on those days against its average on every day.
    """) if mo.app_meta().mode == "edit" else None
    return


@app.cell
def _(ask):
    # duckdb's dayofweek(): Sunday=0, Monday=1, ... Saturday=6
    WEEKDAYS = {
        "Sunday": 0, "Monday": 1, "Tuesday": 2, "Wednesday": 3,
        "Thursday": 4, "Friday": 5, "Saturday": 6,
    }

    def sales_for_weather(low_temp, high_temp, weekday, weather):
        sql = """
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
        weekday_num = WEEKDAYS[weekday]
        return ask(sql, params=[low_temp, high_temp, weekday_num, weather, weather, weather])

    def sales_detail_for_weather(low_temp, high_temp, weekday, weather, product_name):
        # the individual orders behind one row of sales_for_weather, for one item
        sql = """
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
            )
            SELECT m.date, o.order_id, ol.quantity
            FROM matching_days m
            JOIN orders o ON CAST(o.ordered_at AS DATE) = m.date
            JOIN order_lines ol ON ol.order_id = o.order_id
            JOIN products p ON p.product_id = ol.product_id
            WHERE p.name = ?
            ORDER BY m.date
        """
        weekday_num = WEEKDAYS[weekday]
        return ask(
            sql,
            params=[low_temp, high_temp, weekday_num, weather, weather, weather, product_name],
        )

    return WEEKDAYS, sales_detail_for_weather, sales_for_weather


@app.cell
def _(sales_for_weather):
    # used only by the verification check below, not shown to the manager
    sales_by_weather = sales_for_weather(20, 45, "Tuesday", "snow")
    return (sales_by_weather,)


@app.cell(hide_code=True)
def _(mo):
    # dev notes, not shown once deployed: see README for the AI step explanation
    mo.md(r"""
    ## The AI step

    The manager types a sentence about tomorrow, such as "Tuesday, high of 38,
    snow in the afternoon." A model reads it and pulls out three values: the
    weekday, the forecast high temperature, and the weather type (dry, rain or
    snow). Those values go into `sales_for_weather` above as parameters, never
    as text pasted into the SQL. The product needs this step because a manager
    reads a forecast as a sentence, not as three fields to fill in.

    **Set up once:** add `OPENROUTER_API_KEY=` to `.env` in the root folder.
    `.env` is not committed.
    """) if mo.app_meta().mode == "edit" else None
    return


@app.cell
def _(mo):
    import os

    from dotenv import load_dotenv

    _env_file = mo.notebook_dir() / ".env"
    if _env_file.exists():
        load_dotenv(_env_file, override=True)
    mo.stop(
        not os.environ.get("OPENROUTER_API_KEY"),
        "Set OPENROUTER_API_KEY: in .env locally, or in the service's environment variables on Render.",
    )

    import anthropic

    MODEL = "deepseek/deepseek-v4.1-flash-1017"
    client = anthropic.Anthropic(
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api",
    )
    return MODEL, client


@app.cell
def _(MODEL, client):
    import json

    INSTRUCTIONS = (
        "Read a café shift manager's sentence about tomorrow's weather. Reply with "
        'JSON only, with three keys: "weekday", one of Monday, Tuesday, Wednesday, '
        "Thursday, Friday, Saturday, Sunday, or null if none is named; "
        '"high_temp", the forecast high temperature in Fahrenheit as a number, or '
        'null if none is given; "weather", one of "dry", "rain", or "snow", or '
        "null if none is given."
    )

    def text_of(model_reply):
        return "".join(block.text for block in model_reply.content if block.type == "text")

    def read_json(text):
        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
        return json.loads(text)

    def ask_for_values(sentence):
        model_reply = client.messages.create(
            model=MODEL,
            max_tokens=200,
            thinking={"type": "disabled"},
            system=INSTRUCTIONS,
            messages=[{"role": "user", "content": sentence}],
        )
        try:
            values = read_json(text_of(model_reply))
        except json.JSONDecodeError:
            return {"not JSON": text_of(model_reply)}
        if not isinstance(values, dict):
            return {"not a JSON object": text_of(model_reply)}
        return values

    return (ask_for_values,)


@app.cell(hide_code=True)
def _(mo):
    # dev notes, not shown once deployed: see README for the AI step explanation
    mo.md(r"""
    `check_values` lists what is wrong with a reply; an empty list means it can be
    used. A `None` is not a problem by itself: it means the manager's sentence left
    that value out, and `prep_plan` below asks for it instead of guessing.
    """) if mo.app_meta().mode == "edit" else None
    return


@app.cell
def _(WEEKDAYS):
    def check_values(values):
        problems = []
        weekday = values.get("weekday")
        if weekday is not None and weekday not in WEEKDAYS:
            problems.append(f"not a weekday: {weekday!r}")
        high_temp = values.get("high_temp")
        if high_temp is not None and (
            not isinstance(high_temp, int | float) or isinstance(high_temp, bool)
        ):
            problems.append(f"the high temperature is not a number: {high_temp!r}")
        weather = values.get("weather")
        if weather is not None and weather not in ("dry", "rain", "snow"):
            problems.append(f"not a weather type: {weather!r}")
        return problems

    return (check_values,)


@app.cell
def _(ask_for_values, check_values, sales_for_weather):
    # the temperature window around the forecast high, in °F
    TEMP_WINDOW = 10

    def prep_plan(sentence):
        values = ask_for_values(sentence)
        problems = check_values(values)
        if problems:
            return "The AI step could not read that: " + "; ".join(problems)
        if values.get("weekday") is None or values.get("high_temp") is None or values.get("weather") is None:
            return "Tell me the weekday, the forecast high, and whether it's dry, rain or snow."
        low_temp = values["high_temp"] - TEMP_WINDOW
        high_temp = values["high_temp"] + TEMP_WINDOW
        weekday = values["weekday"]
        weather = values["weather"]
        return {
            "sales": sales_for_weather(low_temp, high_temp, weekday, weather),
            "low_temp": low_temp,
            "high_temp": high_temp,
            "weekday": weekday,
            "weather": weather,
        }

    return (prep_plan,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ### What's tomorrow's weather?
    Type a sentence below to see what to prep.
    """)
    return


@app.cell
def _(mo):
    sentence_input = mo.ui.text(
        value="Tuesday, high of 38, snow in the afternoon.",
        label="Tomorrow's weather",
        full_width=True,
    )
    sentence_input
    return (sentence_input,)


@app.cell
def _(pl):
    # the top items, reshaped to one row per item per average, for the chart
    def chart_data(sales, top_n=8):
        return (
            sales.head(top_n)
            .select(["name", "avg_units_matching_days", "avg_units_all_days"])
            .unpivot(
                index="name",
                on=["avg_units_matching_days", "avg_units_all_days"],
                variable_name="which_days",
                value_name="avg_units",
            )
            .with_columns(
                pl.col("which_days").replace(
                    {
                        "avg_units_matching_days": "similar weather days",
                        "avg_units_all_days": "all days",
                    }
                )
            )
        )

    return (chart_data,)


@app.cell
def _(alt, chart_data):
    def chart_for(sales):
        return (
            alt.Chart(chart_data(sales))
            .mark_bar()
            .encode(
                x=alt.X("name:N", sort="-y", title="Menu item"),
                y=alt.Y("avg_units:Q", title="Average units per day"),
                color=alt.Color(
                    "which_days:N",
                    title="",
                    scale=alt.Scale(
                        domain=["similar weather days", "all days"],
                        range=["#87a878", "#800020"],
                    ),
                ),
                xOffset="which_days:N",
            )
            .properties(title="Average units sold per day")
        )

    return (chart_for,)


@app.cell
def _(mo, prep_plan, sentence_input):
    plan_result = prep_plan(sentence_input.value)
    return (plan_result,)


@app.cell
def _(chart_for, mo, plan_result):
    if isinstance(plan_result, str):
        chart_widget = None
        plan_output = mo.callout(plan_result, kind="warn")
    else:
        chart_widget = mo.ui.altair_chart(chart_for(plan_result["sales"]))
        plan_output = mo.vstack(
            [
                chart_widget,
                plan_result["sales"].head(10),
                mo.md(
                    "Weather: [Open-Meteo Historical Weather API]"
                    "(https://archive-api.open-meteo.com/v1/archive), "
                    "for Babson Park, Wellesley, MA."
                ),
            ]
        )
    plan_output
    return (chart_widget,)


@app.cell
def _(chart_widget, mo, plan_result, sales_detail_for_weather):
    # clicking a bar above shows the individual orders behind its average
    mo.stop(chart_widget is None)
    clicked = chart_widget.value
    if len(clicked) == 0:
        detail_output = mo.md("_Click a bar above to see the orders behind that average._")
    else:
        product_name = clicked["name"][0]
        detail = sales_detail_for_weather(
            plan_result["low_temp"],
            plan_result["high_temp"],
            plan_result["weekday"],
            plan_result["weather"],
            product_name,
        )
        detail_output = mo.vstack(
            [
                mo.md(f"**{product_name}**: orders on similar-weather {plan_result['weekday']}s"),
                detail,
            ]
        )
    detail_output
    return


@app.cell(hide_code=True)
def _(mo):
    # dev notes, not shown once deployed: see README for the verification check
    mo.md(r"""
    ## How I know these numbers are right

    `sales_by_weather` above shows, for the placeholder weather (high 20-45°F,
    Tuesday, snow), each item's average units per day on matching days. The cell
    below recomputes one of those numbers, Cookie's average units per day on
    matching days, with plain Python loops over the raw tables instead of SQL,
    and checks it against the SQL result.
    """) if mo.app_meta().mode == "edit" else None
    return


@app.cell
def _(ask, mo, sales_by_weather):
    weather_rows = ask("SELECT date, high_temp_f, precipitation_mm, snowfall_cm FROM daily_weather")
    order_rows = ask("SELECT order_id, CAST(ordered_at AS DATE) AS order_date FROM orders")
    order_line_rows = ask("SELECT order_id, product_id, quantity FROM order_lines")
    product_rows = ask("SELECT product_id, name FROM products")

    # same placeholder weather as sales_by_weather above: high 20-45°F, Tuesday, snow
    low_temp = 20
    high_temp = 45
    weekday_num = 2  # Tuesday, to match duckdb's dayofweek()
    weather_type = "snow"

    matching_dates = set()
    for weather_row in weather_rows.iter_rows(named=True):
        day = weather_row["date"]
        in_range = low_temp <= weather_row["high_temp_f"] <= high_temp
        right_weekday = day.isoweekday() % 7 == weekday_num
        is_dry = weather_row["precipitation_mm"] == 0 and weather_row["snowfall_cm"] == 0
        is_rain = weather_row["precipitation_mm"] > 0 and weather_row["snowfall_cm"] == 0
        is_snow = weather_row["snowfall_cm"] > 0
        right_weather = (
            (weather_type == "dry" and is_dry)
            or (weather_type == "rain" and is_rain)
            or (weather_type == "snow" and is_snow)
        )
        if in_range and right_weekday and right_weather:
            matching_dates.add(day)

    order_date_by_id = {}
    for order_row in order_rows.iter_rows(named=True):
        if order_row["order_date"] in matching_dates:
            order_date_by_id[order_row["order_id"]] = order_row["order_date"]

    product_name_by_id = {}
    for product_row in product_rows.iter_rows(named=True):
        product_name_by_id[product_row["product_id"]] = product_row["name"]

    units_by_product = {}
    dates_by_product = {}
    for line_row in order_line_rows.iter_rows(named=True):
        order_id = line_row["order_id"]
        if order_id in order_date_by_id:
            name = product_name_by_id[line_row["product_id"]]
            units_by_product[name] = units_by_product.get(name, 0) + line_row["quantity"]
            if name not in dates_by_product:
                dates_by_product[name] = set()
            dates_by_product[name].add(order_date_by_id[order_id])

    TARGET_PRODUCT = "Cookie"
    recomputed_avg = round(
        units_by_product[TARGET_PRODUCT] / len(dates_by_product[TARGET_PRODUCT]), 2
    )
    sql_avg = sales_by_weather.filter(
        sales_by_weather["name"] == TARGET_PRODUCT
    )["avg_units_matching_days"][0]

    # not shown once deployed: a check for grading, not something the manager needs
    {
        "product": TARGET_PRODUCT,
        "recomputed in Python": recomputed_avg,
        "from the SQL query": sql_avg,
        "they agree": recomputed_avg == sql_avg,
    } if mo.app_meta().mode == "edit" else None
    return


if __name__ == "__main__":
    app.run()
