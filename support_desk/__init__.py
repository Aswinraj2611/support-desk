"""Support Desk: a Flask app that triages support tickets."""

import logging
import time
import uuid
from collections import Counter
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, abort, g, jsonify, redirect, render_template, request, url_for

from .evidence import analyse_har, analyse_log
from .store import MOVES, Store
from .triage import run_triage

LIMITS = {"customer": 80, "subject": 150, "description": 5000}


def create_app(db_path="support.db", log_dir="logs"):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
    app.config["MAX_FORM_MEMORY_SIZE"] = 2 * 1024 * 1024
    store = Store(db_path)
    log = _set_up_logging(log_dir)

    @app.before_request
    def start():
        g.request_id = uuid.uuid4().hex[:8]
        g.started = time.perf_counter()
        # Stops another website from posting forms to this app.
        origin = request.headers.get("Origin")
        if request.method == "POST" and origin and urlsplit(origin).netloc != request.host:
            abort(403)

    @app.after_request
    def finish(response):
        ms = round((time.perf_counter() - g.started) * 1000)
        log.info("request=%s %s %s status=%s ms=%s", g.request_id, request.method, request.path, response.status_code, ms)
        response.headers["X-Request-ID"] = g.request_id
        return response

    @app.errorhandler(500)
    def crashed(_error):
        # Flask has logged the traceback; the customer only gets an ID to quote.
        log.error("request=%s failed on %s %s", g.request_id, request.method, request.path)
        return render_template("error.html", request_id=g.request_id), 500

    @app.template_filter("when")
    def when(value):
        return datetime.fromisoformat(value).astimezone().strftime("%d %b %Y, %H:%M")

    @app.get("/")
    def index():
        status = request.args.get("status")
        if status not in MOVES:
            status = None
        tickets = store.list()
        return render_template(
            "index.html",
            tickets=[t for t in tickets if status in (None, t["status"])],
            counts=Counter(t["status"] for t in tickets),
            overdue=sum(t["overdue"] for t in tickets),
            total=len(tickets), status=status, statuses=list(MOVES),
        )

    @app.get("/tickets/new")
    def new_ticket():
        return render_template("new.html", form={}, error=None)

    @app.post("/tickets")
    def add_ticket():
        try:
            ticket_id = _add(request.form, request.files)
        except ValueError as error:
            return render_template("new.html", form=request.form, error=str(error)), 400
        return redirect(url_for("show_ticket", ticket_id=ticket_id))

    @app.get("/tickets/<int:ticket_id>")
    def show_ticket(ticket_id, error=None):
        ticket = store.get(ticket_id) or abort(404)
        return render_template("ticket.html", t=ticket, moves=MOVES[ticket["status"]], error=error)

    @app.post("/tickets/<int:ticket_id>/status")
    def move_ticket(ticket_id):
        try:
            store.move(ticket_id, request.form.get("status", ""), request.form.get("note", "").strip()[:2000])
        except LookupError:
            abort(404)
        except ValueError as error:
            return show_ticket(ticket_id, error=str(error)), 400
        return redirect(url_for("show_ticket", ticket_id=ticket_id))

    @app.get("/api/tickets")
    def api_list():
        return jsonify(store.list())

    @app.get("/api/tickets/<int:ticket_id>")
    def api_show(ticket_id):
        return jsonify(store.get(ticket_id) or abort(404))

    def _add(form, files):
        values = {name: form.get(name, "").strip() for name in LIMITS}
        for name, limit in LIMITS.items():
            if not values[name]:
                raise ValueError(f"Please fill in the {name}.")
            if len(values[name]) > limit:
                raise ValueError(f"The {name} can have at most {limit} characters.")
        evidence = {}
        if form.get("log", "").strip():
            evidence["log"] = analyse_log(form["log"])
        har = files.get("har")
        if har and har.filename:
            evidence["network"] = analyse_har(har.read())
        triage = run_triage(values["subject"], values["description"], evidence)
        ticket_id = store.add(**values, evidence=evidence, triage=triage)
        log.info("request=%s ticket=%s triaged by=%s severity=%s escalated=%s", g.request_id, ticket_id,
                 triage["source"], triage["severity"], bool(triage["escalation_reasons"]))
        return ticket_id

    return app


def _set_up_logging(log_dir):
    """Write everything to logs/app.log, starting a new file at 1 MB and keeping three old ones."""
    Path(log_dir).mkdir(exist_ok=True)
    log = logging.getLogger("support_desk")
    log.setLevel(logging.INFO)
    for old in log.handlers[:]:
        log.removeHandler(old)
        old.close()
    handler = RotatingFileHandler(Path(log_dir) / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    log.addHandler(handler)
    return log
