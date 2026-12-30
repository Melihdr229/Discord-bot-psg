import os
import logging
from threading import Thread
from flask import Flask

app = Flask(__name__)
logging.getLogger("werkzeug").setLevel(logging.ERROR)


@app.route("/")
@app.route("/health")
def home():
    return "OK", 200


def run():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, use_reloader=False, threaded=True)


def keep_alive():
    t = Thread(target=run, daemon=True)
    t.start()
