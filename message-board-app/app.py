import os
import time
import pymysql
from flask import Flask, render_template, request, redirect, jsonify, g, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)

REQUESTS = Counter("http_requests_total", "Total HTTP requests",
                   ["method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency",
                    ["endpoint"])
_table_ready = False


def get_conn():
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", "root"),
        database=os.getenv("MYSQL_DB", "devops"),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def ensure_table():
    global _table_ready
    if _table_ready:
        return
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    conn.close()
    _table_ready = True


@app.before_request
def start_timer():
    g.start = time.time()


@app.after_request
def record_metrics(resp):
    if request.endpoint and request.endpoint != "metrics":
        LATENCY.labels(request.endpoint).observe(time.time() - g.start)
        REQUESTS.labels(request.method, request.endpoint, resp.status_code).inc()
    return resp


@app.route("/")
def index():
    ensure_table()
    conn = get_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT message, created_at FROM messages ORDER BY id DESC")
        rows = cur.fetchall()
    conn.close()
    return render_template("index.html", messages=rows)


@app.route("/submit", methods=["POST"])
def submit():
    ensure_table()
    text = request.form.get("message", "").strip()
    if text:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("INSERT INTO messages (message) VALUES (%s)", (text,))
        conn.close()
    return redirect("/")


@app.route("/health")
def health():
    return jsonify(status="ok")


@app.route("/ready")
def ready():
    try:
        get_conn().close()
        return jsonify(status="ready")
    except Exception:
        return jsonify(status="db unavailable"), 503


@app.route("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)