"""Parquet Edit in JupyterLab: controlla e corregge dataset JSONL e Parquet. La parte che gira nel server di Jupyter."""


def _jupyter_server_extension_points():
    return [{"module": "parquet_edit_jupyterlab"}]


def _load_jupyter_server_extension(app):
    from .host import handlers
    app.web_app.add_handlers(".*$", handlers(app.web_app.settings["base_url"]))
