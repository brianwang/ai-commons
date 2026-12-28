import json
import os
import re
import secrets
import sqlite3
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import click
from flask import Flask, abort, g, jsonify, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

import inference

ROOT = Path(__file__).resolve().parent
DAY = 86400


def require(ok, reason="当前状态或身份不允许该操作"):
    if not ok:
        abort(409, reason)


def field(k, limit=800):
    v = request.form.get(k, "").strip()
    require(0 < len(v) <= limit, f"请检查 {k} 必填且长度不超过 {limit}")
    return v


def number(k):
    value = field(k, 10)
    require(re.fullmatch("[0-9]+", value), "请填写非负整数")
    return int(value)


def record(job, actor, action, detail):
    g.db.execute(
        "INSERT INTO event(job,actor,action,detail,at) VALUES(?,?,?,?,?)",
        (job, actor, action, json.dumps(detail, ensure_ascii=False), int(time.time())),
    )


def advance():
    now = int(time.time())
    for old, new, days in [
        ("submitted", "review", 2),
        ("rejected", "closed", 7),
        ("review", "overdue", 3),
    ]:
        for j in g.db.execute(
            "SELECT id,changed FROM job WHERE state=? AND changed<=?",
            (old, now - days * DAY),
        ).fetchall():
            g.db.execute(
                "UPDATE job SET state=?,changed=? WHERE id=?",
                (new, j["changed"] + days * DAY, j["id"]),
            )
            record(j["id"], "system", "timeout", new)


def paused(shop):
    return g.db.execute(
        "SELECT 1 FROM job WHERE shop=? AND state IN ('overdue','replace','consented')",
        (shop,),
    ).fetchone()


KINDS = {
    "cost": "外部实付成本",
    "income": "外部经营收入",
    "grant": "外部资助",
    "free": "抵扣免费额度",
    "estimate": "估算或无偿成本",
    "pending": "缺凭证待核",
    "internal": "内部转账（不计合并收入）",
}
COSTS = ("AI", "人工", "食材", "物流", "设备")
PARTIES = ("商家", "组织", "贡献者")


def entries(key):
    return [
        dict(x)
        for x in g.db.execute("SELECT * FROM entry WHERE job=? ORDER BY id", (key,))
    ]


def summary(j):
    rows = entries(j["id"])
    totals = {p: {k: 0 for k in KINDS} for p in PARTIES}
    pending = set()
    for r in rows:
        if r["checked_by"]:
            totals[r["party"]][r["kind"]] += r["amount"]
            if r["kind"] == "pending":
                if r["original"]:
                    pending.discard(r["original"])
                else:
                    pending.add(r["id"])
    sums = {k: sum(v[k] for v in totals.values()) for k in KINDS}
    paid = sums["cost"]
    unverified = sum(not r["checked_by"] for r in rows) + len(pending)
    budget_used = paid + sum(
        r["amount"]
        for r in rows
        if r["kind"] == "cost" and not r["checked_by"] and not r["original"]
    )
    last = g.db.execute(
        "SELECT action FROM event WHERE job=? AND action IN ('entry','reverse','check','settle','deliver','outcome','predict','failed') ORDER BY id DESC LIMIT 1",
        (j["id"],),
    ).fetchone()
    complete = bool(last and last[0] == "settle" and not unverified)
    net = sums["income"] - paid
    return dict(
        **sums,
        parties=totals,
        unverified=unverified,
        net=net,
        with_grant=net + sums["grant"],
        over_budget=budget_used > j["budget"],
        per_meal=paid + sums["estimate"]
        if complete and j["state"] == "delivered"
        else None,
    )


def account(j, name, action):
    key, proof = j["id"], field("proof")
    require(
        name == j["reviewer"] if action in ("check", "settle") else name == j["shop"]
    )
    if action == "settle":
        require(
            j["state"] == "delivered"
            and summary(j)["unverified"] == 0
            and entries(key),
            "未交付、无账目或有待核项目",
        )
        rows = entries(key)
        reversed_ids = {r["original"] for r in rows}
        covered = {
            r["category"]
            for r in rows
            if r["kind"] in ("cost", "estimate")
            and not r["original"]
            and r["id"] not in reversed_ids
        }
        missing = set(COSTS) - covered
        require(
            not missing, "缺少成本凭证（零成本也需依据） " + "、".join(sorted(missing))
        )
        record(key, name, action, proof)
        return
    if action == "check":
        ref = number("ref")
        require(
            g.db.execute(
                "UPDATE entry SET checked_by=? WHERE id=? AND job=? AND checked_by IS NULL",
                (name, ref, key),
            ).rowcount
            == 1
        )
    else:
        original = None
        if action == "reverse":
            original = number("ref")
            r = g.db.execute(
                "SELECT * FROM entry WHERE job=? AND id=? AND original IS NULL",
                (key, original),
            ).fetchone()
            require(r)
            category = r["category"]
            party, kind, amount, quantity, unit = (
                r["party"],
                r["kind"],
                -r["amount"],
                -r["quantity"],
                r["unit"],
            )
        else:
            party, kind, amount, quantity, unit = (
                field("party"),
                field("kind"),
                number("amount"),
                number("quantity"),
                field("unit", 16),
            )
            category = field("category") if kind in ("cost", "estimate") else "其他"
            require(category in (*COSTS, "其他"))
            require(
                party in PARTIES
                and kind in KINDS
                and quantity > 0
                and (kind != "pending" or amount == 0)
            )
        ref = g.db.execute(
            "INSERT INTO entry(job,party,kind,amount,quantity,unit,proof,original,category) VALUES(?,?,?,?,?,?,?,?,?)",
            (key, party, kind, amount, quantity, unit, proof, original, category),
        ).lastrowid
    record(key, name, action, dict(ref=ref, proof=proof))


def latest(key, action):
    row = g.db.execute(
        "SELECT detail FROM event WHERE job=? AND action=? ORDER BY id DESC LIMIT 1",
        (key, action),
    ).fetchone()
    return json.loads(row[0]) if row else None


def planning(j, name, action):
    key = j["id"]
    require(name == j["shop"] and j["state"] != "closed")
    proof = field("proof")
    forecast = latest(key, "predict")
    decision = latest(key, "decide")
    if action == "decide":
        require(forecast and latest(key, "submit") and not decision)
        record(key, name, action, {"actual": number("actual"), "proof": proof})
        return
    data = {k: number(k) for k in ("sold", "prepared", "waste", "missing")}
    require(
        data["sold"] + data["waste"] <= data["prepared"], "售出和报废合计超过备餐数"
    )
    if action == "outcome":
        require(decision and not latest(key, "outcome"))
        error = forecast["portions"] - data["sold"] - data["missing"]
        record(key, name, action, dict(data, error=error, proof=proof))
        return
    require(
        not forecast
        and j["state"] in ("draft", "open")
        and not summary(j)["over_budget"]
    )
    try:
        day = date.fromisoformat(field("day")).isoformat()
    except ValueError:
        abort(409, "日期无效")
    data.update(day=day, plan=number("plan"), price=number("price"))
    previous = g.db.execute(
        "SELECT e.job,e.detail FROM event e JOIN job j ON e.job=j.id WHERE j.shop=? AND j.title=? AND e.action='outcome' ORDER BY e.id DESC LIMIT 1",
        (name, j["title"]),
    ).fetchone()
    if previous:
        prev = json.loads(previous["detail"])
        data["previous"] = {
            k: prev[k] for k in ("sold", "prepared", "waste", "missing", "error")
        }
    last = g.db.execute(
        "SELECT action,at FROM event WHERE job=? AND action IN ('attempt','failed') ORDER BY id DESC LIMIT 1",
        (key,),
    ).fetchone()
    require(
        not last or last[0] == "failed" or time.time() - last[1] > 120, "推理中，请稍候"
    )
    record(
        key,
        name,
        "attempt",
        dict(
            data=data,
            proof=proof,
            model=inference.MODEL,
            template=inference.VERSION,
            prior_job=previous[0] if previous else None,
        ),
    )
    g.db.commit()  # Keep the writer lock free while the local model runs.
    try:
        output = inference.predict(data)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        record(key, name, "failed", type(exc).__name__)
        return
    baseline = data["sold"] + data["missing"]
    output.update(
        baseline=baseline,
        warning=abs(output["portions"] - baseline) > max(1, baseline // 5),
    )
    record(key, name, "predict", output)


def transition(j, user, action):
    name, state, key = user["name"], j["state"], j["id"]
    shop = name == j["shop"]
    reviewer = name == j["reviewer"]
    worker = name == j["worker"]
    text = field("proof")
    code = None
    if action == "approve":
        require(reviewer and state == "draft" and not paused(j["shop"]))
        require(latest(key, "predict"), "尚无有效的 AI 建议，须由商家先运行本地预测")
        new = "open"
    elif action == "take":
        require(
            user["active"]
            and user["agreement"]
            and not shop
            and not reviewer
            and state == "open"
            and not paused(j["shop"])
        )
        g.db.execute("UPDATE job SET worker=?,contract=? WHERE id=?", (name, text, key))
        new = "reserved"
    elif action == "submit":
        require(worker and state == "reserved")
        new = "submitted"
    elif action in ("accept", "reject"):
        require(
            (shop and state == "submitted")
            or (reviewer and state in ("review", "overdue"))
        )
        new = "owed" if action == "accept" else ("rejected" if shop else "closed")
    elif action == "appeal":
        require(worker and state == "rejected")
        new = "review"
    elif action == "cancel":
        require(
            (shop and state in ("draft", "open")) or (reviewer and state == "reserved")
        )
        new = "closed"
    elif action == "consent":
        require(worker and state == "replace")
        new = "consented"
    elif action == "stock":
        require(shop and state in ("owed", "consented"))
        g.db.execute("INSERT INTO receipt(proof,job) VALUES(?,?)", (text, key))
        new, code = "ready", secrets.token_hex(6)
    elif action == "loss":
        require(shop and state in ("ready", "owed"))
        new = "replace"
    elif action == "deliver":
        require(
            shop
            and state in ("ready", "delivered")
            and secrets.compare_digest(j["code"].encode(), text.encode())
        )
        if state == "delivered":
            return
        code = j["code"]
        text = "现场双方确认"
        new = "delivered"
    else:
        abort(404)
    g.db.execute(
        "UPDATE job SET state=?,changed=?,code=? WHERE id=?",
        (new, int(time.time()), code, key),
    )
    record(key, name, action, {"from": state, "to": new, "proof": text})


def create_app(path=None):
    app = Flask(__name__)
    dbfile = Path(path or ROOT / "instance" / "commons.db")
    dbfile.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    app.config.update(
        SECRET_KEY=os.environ.get("COMMONS_SESSION_KEY") or secrets.token_hex(32),
        MAX_CONTENT_LENGTH=32768,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=os.getenv("COMMONS_HTTPS") == "1",
    )

    def connect():
        g.db = sqlite3.connect(dbfile, timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")

    @app.teardown_appcontext
    def close(error):
        if "db" in g:
            g.db.close()

    with app.app_context():
        connect()
        g.db.executescript((ROOT / "schema.sql").read_text())

    @app.cli.command("verify")
    @click.argument("name")
    @click.argument("role", type=click.Choice(["member", "shop", "review"]))
    @click.argument("ref")
    def verify(name, role, ref):
        """Registrar only. Reference an offline, signed A agreement."""
        connect()
        with g.db:
            if (
                not ref.strip()
                or g.db.execute(
                    "UPDATE member SET role=?,agreement=? WHERE name=? AND agreement IS NULL AND active=1",
                    (role, ref, name),
                ).rowcount
                != 1
            ):
                raise click.ClickException("成员不存在、已退出或已核验")
            record(None, name, "verify", [role, ref])

    @app.before_request
    def prepare():
        if request.endpoint == "static":
            return
        session.setdefault("csrf", secrets.token_urlsafe(24))
        if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
            abort(403)
        connect()
        with g.db:
            g.db.execute("BEGIN IMMEDIATE")
            advance()
        g.user = g.db.execute(
            "SELECT * FROM member WHERE name=?", (session.get("user"),)
        ).fetchone()

    @app.after_request
    def private(r):
        r.headers["Cache-Control"] = "no-store"
        r.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
        )
        return r

    @app.post("/act/<action>")
    def act(action):
        try:
            with g.db:
                g.db.execute("BEGIN IMMEDIATE")
                if action in ("join", "login"):
                    name = field("name", 32)
                    password = field("password", 128)
                    if action == "join":
                        require(
                            re.fullmatch(r"[\w-]{2,32}", name)
                            and name != "system"
                            and len(password) >= 12
                            and field("consent") == "yes",
                            "请确认同意条款、昵称及口令长度",
                        )
                        g.db.execute(
                            "INSERT INTO member(name,password) VALUES(?,?)",
                            (name, generate_password_hash(password)),
                        )
                        record(None, name, "join", "v0.1")
                    else:
                        row = g.db.execute(
                            "SELECT password FROM member WHERE name=?", (name,)
                        ).fetchone()
                        require(
                            row and check_password_hash(row[0], password),
                            "昵称或口令不正确",
                        )
                    session.clear()
                    session.update(user=name, csrf=secrets.token_urlsafe(24))
                elif action == "logout":
                    session.clear()
                else:
                    if not g.user:
                        abort(403)
                    user = g.db.execute(
                        "SELECT * FROM member WHERE name=?", (g.user["name"],)
                    ).fetchone()
                    name = user["name"]
                    if action == "exit":
                        require(user["active"])
                        if user["role"] != "member":
                            require(
                                not g.db.execute(
                                    "SELECT 1 FROM job WHERE (shop=? OR reviewer=?) AND state NOT IN ('closed','delivered')",
                                    (name, name),
                                ).fetchone(),
                                "须交接在途责任",
                            )
                        g.db.execute(
                            "UPDATE member SET active=0,resources='' WHERE name=?",
                            (name,),
                        )
                        record(None, name, "exit", "保留履约权")
                    elif action == "resource":
                        require(user["active"])
                        resources = request.form.get("resources", "").strip()
                        require(len(resources) <= 400)
                        g.db.execute(
                            "UPDATE member SET resources=? WHERE name=?",
                            (resources, name),
                        )
                        record(None, name, "resource", bool(resources))
                    elif action == "create":
                        require(
                            user["active"]
                            and user["role"] == "shop"
                            and not paused(name)
                        )
                        reviewer = field("reviewer", 32)
                        require(
                            g.db.execute(
                                "SELECT 1 FROM member WHERE name=? AND active AND role='review'",
                                (reviewer,),
                            ).fetchone(),
                            "须填写已核验的独立复核员",
                        )
                        key = g.db.execute(
                            "INSERT INTO job(title,terms,budget,agreement,backup,shop,reviewer,changed,slot) VALUES (?,?,?,?,?,?,?,?,?)",
                            (
                                field("title", 80),
                                field("terms"),
                                number("budget"),
                                field("agreement"),
                                field("backup"),
                                name,
                                reviewer,
                                int(time.time()),
                                field("slot", 80),
                            ),
                        ).lastrowid
                        record(key, name, "create", "v0.1")
                    else:
                        j = g.db.execute(
                            "SELECT * FROM job WHERE id=?", (number("job"),)
                        ).fetchone()
                        require(j)
                        if action in ("entry", "reverse", "check", "settle"):
                            account(j, name, action)
                        elif action in ("predict", "decide", "outcome"):
                            planning(j, name, action)
                        else:
                            if action in ("approve", "take"):
                                require(
                                    not summary(j)["over_budget"], "预算超限，暂停发单"
                                )
                            transition(j, user, action)
        except sqlite3.IntegrityError:
            abort(409, "重复登记或约束冲突，请重新核对原单")
        return redirect("/", 303)

    @app.get("/export/<int:key>")
    def export(key):
        j = g.db.execute("SELECT * FROM job WHERE id=?", (key,)).fetchone()
        if not g.user or not j or g.user["name"] not in (j["shop"], j["reviewer"]):
            abort(403)
        return jsonify(
            summary=summary(j),
            entries=entries(key),
            job={k: j[k] for k in j.keys() if k != "code"},
            events=[
                dict(e)
                for e in g.db.execute(
                    "SELECT * FROM event WHERE job=? ORDER BY id", (key,)
                )
            ],
        )

    @app.get("/")
    def home():
        jobs = []
        if g.user:
            me = g.user["name"]
            for row in g.db.execute(
                "SELECT * FROM job WHERE ? IN (shop,reviewer,worker) OR state='open' ORDER BY id DESC",
                (me,),
            ):
                j = dict(row)
                j["staff"] = me in (row["shop"], row["reviewer"])
                if j["staff"]:
                    j["rows"] = entries(row["id"])
                    j["totals"] = summary(row)
                j["forecast"] = latest(j["id"], "predict")
                j["figures"] = (
                    (latest(j["id"], "attempt") or {}).get("data")
                    if j["forecast"]
                    else None
                )
                j["decision"] = latest(j["id"], "decide")
                j["outcome"] = latest(j["id"], "outcome")
                j["events"] = []
                for e in g.db.execute(
                    "SELECT * FROM event WHERE job=? ORDER BY id DESC", (j["id"],)
                ):
                    info = json.loads(e["detail"])
                    if j["staff"] or (
                        me == row["worker"]
                        and e["action"]
                        in (
                            "take",
                            "submit",
                            "accept",
                            "reject",
                            "appeal",
                            "loss",
                            "stock",
                            "deliver",
                            "consent",
                            "timeout",
                            "cancel",
                        )
                    ):
                        j["events"].append(
                            (
                                datetime.fromtimestamp(
                                    e["at"], timezone(timedelta(hours=8))
                                ).strftime("%m-%d %H:%M"),
                                e["action"],
                                info.get("proof", info)
                                if isinstance(info, dict)
                                else info,
                            )
                        )
                jobs.append(j)
        return render_template(
            "index.html", u=g.user, jobs=jobs, kinds=KINDS, parties=PARTIES, costs=COSTS
        )

    @app.get("/rules")
    def rules():
        from flask import Response

        return Response((ROOT / "CHARTER.md").read_text(), mimetype="text/plain")

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5271)
