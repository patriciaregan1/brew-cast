import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    return


@app.cell
def _():
    from datetime import datetime 

    def get_current_timestamp(): 
        return datetime.now().strftime('%Y-%m-%dn%H: %M:%S') 

    get_current_timestamp()
    return


if __name__ == "__main__":
    app.run()
