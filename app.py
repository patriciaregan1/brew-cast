import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _():
    from datetime import datetime 

    def get_current_timestamp(): 
        return datetime.now().strftime('%Y-%m-%dn%H: %M:%S') 

    get_current_timestamp()
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    brew - cast : A prep planner for Babson Bean Café: type tomorrow's weather, see what sold on days like it.
    """)
    return


if __name__ == "__main__":
    app.run()
