import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from app import create_app


class Pilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.db"
        self.app = create_app(self.path)
        self.app.testing = True
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.clients = {}
        for name, role in [
            ("shop", "shop"),
            ("audit", "review"),
            ("one", "member"),
            ("two", "member"),
        ]:
            c = self.clients[name] = self.app.test_client()
            with c.session_transaction() as s:
                s["csrf"] = "test"
            self.do(name, "join", name=name, password="temporary pass", consent="yes")
            result = self.app.test_cli_runner().invoke(
                args=["verify", name, role, "A-" + name]
            )
            self.assertEqual(result.exit_code, 0, result.output)
        self.do(
            "shop",
            "create",
            title="测试餐",
            agreement="B-1",
            slot="kitchen-1",
            backup="备用凭证",
            terms="核查备餐单，次日自提",
            reviewer="audit",
            budget=500,
        )
        self.stats = dict(
            day="2026-12-27",
            sold=15,
            prepared=18,
            waste=3,
            missing=2,
            price=350,
            plan=19,
            proof="日报",
        )
        if self._testMethodName != "test_no_forecast":
            with patch(
                "inference.predict",
                return_value={"portions": 17, "input": 20, "output": 2},
            ):
                self.do("shop", "predict", **self.stats)
            self.do("audit", "approve", proof="B-核实")

    def test_no_forecast(self):
        with patch("inference.predict", side_effect=OSError()):
            self.do("shop", "predict", **self.stats)
        self.assertEqual(
            self.val("select count(*) from event where action='failed'"), 1
        )
        self.do("audit", "approve", proof="未生成", expect=409)

    def test_unique_slot(self):
        self.do(
            "shop",
            "create",
            title="第二单",
            agreement="B-3",
            slot="kitchen-1",
            backup="备",
            terms="供餐",
            reviewer="audit",
            budget=500,
            expect=409,
        )

    def test_settlement(self):
        self.do("one", "take", proof="C-1")
        self.do("one", "submit", proof="核对")
        self.do("shop", "accept", proof="签收")
        self.do("shop", "stock", proof="实物 1")
        code = self.val("select code from job")
        self.do("shop", "deliver", proof=code)
        row = dict(party="商家", quantity=1, unit="项")
        self.do("shop", "entry", kind="grant", amount=100, proof="补贴", **row)
        self.do("audit", "check", ref=1, proof="核")
        self.do("audit", "settle", proof="未核成本", expect=409)
        for n, category in enumerate(["AI", "人工", "食材", "物流", "设备"], 2):
            self.do(
                "shop",
                "entry",
                kind="cost",
                category=category,
                amount=0 if category == "物流" else 10,
                proof=category + "依据",
                **row,
            )
            self.do("audit", "check", ref=n, proof="核")
        self.do("audit", "settle", proof="核实完成")
        self.assertEqual(
            self.clients["shop"].get("/export/1").json["summary"]["per_meal"], 40
        )

    def test_delivery_retry(self):
        self.do("one", "take", proof="C-1")
        self.do("one", "submit", proof="核对")
        self.do("shop", "accept", proof="通过")
        self.do("shop", "stock", proof="入库 1")
        code = self.val("select code from job")
        for _ in range(2):
            self.do("shop", "deliver", proof=code)
        self.assertEqual(
            self.val("select count(*) from event where action='deliver'"), 1
        )

    def do(self, actor, action, expect=303, **fields):
        c = self.clients[actor]
        with c.session_transaction() as s:
            token = s["csrf"]
        r = c.post("/act/" + action, data=dict({"csrf": token, "job": 1}, **fields))
        self.assertEqual(r.status_code, expect, (action, r.data[:250]))
        return r

    def val(self, query):
        return self.db.execute(query).fetchone()[0]

    def test_flow(self):
        def race(name):
            c = self.clients[name]
            with c.session_transaction() as s:
                return c.post(
                    "/act/take", data=dict(job=1, csrf=s["csrf"], proof="C-" + name)
                ).status_code

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(race, ["one", "two"])), [303, 409])
        occupied = self.val("select count(*) from job where worker is not null")
        self.assertEqual(occupied, 1)
        who = self.val("select worker from job")
        self.do(who, "submit", proof="验收材料")
        self.do("shop", "accept", proof="核对通过")
        self.do("shop", "accept", proof="重复", expect=409)
        self.do(who, "exit")
        self.do("shop", "stock", proof="入库 001")
        code = self.val("select code from job")
        self.do("shop", "deliver", proof="错码", expect=409)
        self.do("shop", "loss", proof="包装破损")
        self.do("shop", "stock", proof="替代餐", expect=409)
        self.do(who, "consent", proof="同意约定替代方案")
        self.do("shop", "stock", proof="入库 001", expect=409)
        self.do("shop", "stock", proof="替代餐")
        self.do("shop", "deliver", proof=code, expect=409)
        self.do("shop", "deliver", proof=self.val("select code from job"))
        self.do("shop", "deliver", proof=code, expect=409)
        self.assertEqual(
            self.val("select count(*) from event where action='deliver'"), 1
        )
        self.assertEqual(self.val("select state from job"), "delivered")

    def test_review(self):
        self.do("shop", "take", proof="C-X", expect=409)
        self.do("one", "take", proof="C-1")
        self.do("one", "submit", proof="复核记录")
        self.do("one", "accept", proof="本人", expect=409)
        self.do("shop", "reject", proof="字段缺失")
        self.do("one", "appeal", proof="附页已给")
        self.do("shop", "accept", proof="越权", expect=409)
        self.do("audit", "accept", proof="复核通过")
        self.assertEqual(self.val("select state from job"), "owed")

    def test_timeout(self):
        self.do("one", "take", proof="C-1")
        self.do("one", "submit", proof="已交付")
        self.db.execute("update job set changed=changed-172801")
        self.db.commit()
        self.do("shop", "accept", proof="迟到", expect=409)
        self.do("audit", "accept", proof="复核")
        self.assertEqual(self.val("select state from job"), "owed")

    def test_privacy(self):
        self.assertEqual(self.clients["one"].post("/act/exit").status_code, 403)
        self.assertEqual(self.clients["two"].get("/export/1").status_code, 403)

    def test_feedback(self):
        stats = self.stats
        with patch(
            "inference.predict", return_value={"portions": 17, "input": 20, "output": 2}
        ) as model:
            self.do("one", "take", proof="C-1")
            self.do("one", "submit", proof="纠错")
            self.do("shop", "decide", actual=18, proof="未采纳")
            self.do(
                "shop",
                "outcome",
                sold=16,
                prepared=18,
                waste=2,
                missing=0,
                proof="盘点证据",
            )
            self.do(
                "shop",
                "create",
                title="测试餐",
                agreement="B-2",
                slot="kitchen-2",
                backup="备用",
                terms="餐食",
                reviewer="audit",
                budget=300,
            )
            self.do("shop", "predict", job=2, **dict(stats, day="2026-12-28"))
            data = model.call_args.args[0]
            self.assertIn("previous", data)
            self.assertEqual(data["previous"]["error"], 1)
            self.assertNotIn("盘点证据", str(data))

    def test_ledger(self):
        row = dict(
            kind="cost",
            category="食材",
            amount=350,
            proof="分类凭证 1",
            party="商家",
            quantity=150,
            unit="克",
        )
        self.do("shop", "entry", **row)
        self.do("shop", "entry", **row, expect=409)
        self.do("shop", "check", ref=1, proof="自审", expect=409)
        summary = lambda: self.clients["shop"].get("/export/1").json["summary"]
        self.assertIsNone(summary()["per_meal"])
        self.do("audit", "check", ref=1, proof="原票")
        self.assertEqual(summary()["cost"], 350)
        self.do("shop", "reverse", ref=1, proof="错单")
        self.do("audit", "check", ref=2, proof="复核")
        self.assertEqual(summary()["cost"], 0)
        self.do("shop", "reverse", ref=1, proof="重复", expect=409)
        self.do("shop", "entry", **dict(row, amount=501, proof="超支"))
        self.assertTrue(summary()["over_budget"])

    def test_pages(self):
        text = self.app.test_client().get("/").get_data(as_text=True)
        self.assertIn("免费加入", text)
        for user in self.clients.values():
            self.assertEqual(user.get("/").status_code, 200)
        self.assertNotIn(
            "备用凭证", self.clients["one"].get("/").get_data(as_text=True)
        )
        self.assertIn("备用凭证", self.clients["audit"].get("/").get_data(as_text=True))


class Forecast(unittest.TestCase):
    def test_choice(self):
        from inference import options

        data = {"sold": 15, "missing": 2, "plan": 19}
        self.assertEqual(options(data), {"demand": 17, "plan": 19})
        data["previous"] = {"sold": 12, "missing": 1, "error": 20}
        self.assertEqual(options(data), {"demand": 17, "plan": 19, "mean": 15})
