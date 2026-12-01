import copy
import random
import re
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from app import app
from database import CONFIG as C, FETCH, connect, initialize
from engine import assess, simulate

GOLDEN = [
    (93,21000,10000,{}),
    (50,2000,2000,{}),
    (33,0,0,{}),
    (None,None,None,{}),
    (99,None,None,{"Circular money":"HIGH","Own-account inflow":"Info"}),
    (63,None,None,{"Window dressing":"HIGH"}),
]

class PassportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"test.db"
        initialize(self.path)
        self.db=connect(self.path)
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.db.close)
        previous=app.config["DATABASE"]
        app.config["DATABASE"]=self.path
        self.addCleanup(app.config.update,DATABASE=previous)
        self.addCleanup(app.config.update,VERIFICATION_MODE=app.config["VERIFICATION_MODE"])
        self.addCleanup(app.config.update,BYPASS_IDENTITY_CHECKS=app.config["BYPASS_IDENTITY_CHECKS"])
        app.config["VERIFICATION_MODE"]="demo"
        app.config["BYPASS_IDENTITY_CHECKS"]=False
        self.client=app.test_client()

    def data(self,pid):
        profile=self.db.execute("SELECT * FROM profiles WHERE id=?",(pid,)).fetchone()
        rows=self.db.execute("SELECT * FROM bank_tx WHERE profile=?",(pid,)).fetchall()
        return profile,[dict(row) for row in rows]

    def test_goldens_and_shuffle(self):
        for pid,expected in enumerate(GOLDEN,1):
            with self.subTest(pid=pid):
                p,rows=self.data(pid)
                a=assess(p,rows,FETCH,C)
                self.assertEqual((a["score"],a["maximum"],a["first"],a["flags"]),expected)
                random.Random(437).shuffle(rows)
                self.assertEqual(a,assess(p,rows,FETCH,C))
                self.assertAlmostEqual(sum(a["platforms"].values()),a["total"])
                self.assertAlmostEqual(sum(a["categories"].values()),a["raw"])

    def test_small_change(self):
        p,rows=self.data(1)
        before=assess(p,rows,FETCH,C)
        next(r for r in reversed(rows) if r["note"]=="Partner settlement")["paise"]+=10000
        self.assertLess(abs(before["score"]-assess(p,rows,FETCH,C)["score"]),2)

    def test_direction(self):
        p,rows=self.data(1)
        for r in rows:
            if r["note"].startswith("Partner"): r["paise"]=315500
        steady=assess(p,rows,FETCH,C)
        for r in rows:
            if r["note"].startswith("Partner"):
                r["paise"] *= 1 if int(r["ts"][8:10])%3 else 4
        self.assertGreaterEqual(steady["score"],assess(p,rows,FETCH,C)["score"])

    def test_gate_and_edges(self):
        p,rows=self.data(4)
        self.assertIsNone(assess(p,rows,FETCH,C)["score"])
        p,rows=self.data(1)
        a=assess(p,[],FETCH,C)
        self.assertEqual(a["flags"],{"No recognised source":"HIGH"})
        self.assertIsNone(a["score"])
        rows.append(dict(id=10000,direction="credit",ts=FETCH.isoformat()+"T10:00:00",party="Uber",note="Settlement",paise=100000000))
        a=assess(p,rows,FETCH+timedelta(days=2),C)
        self.assertEqual(a["score"],GOLDEN[0][0])
        self.assertNotIn("Window dressing",a["flags"])

    def test_classification_order_and_circular_boundary(self):
        p,_=self.data(1)
        def row(i,party,note,ts,amount=1000,direction="credit"):
            return dict(id=i,party=party,note=note,ts=ts,direction=direction,paise=amount*100)
        day="2026-11-25T12:00:00"
        rows=[row(1,p["name"],"Swiggy refund",day),row(2,"Swiggy","Loan refund",day),
              row(3,"Swiggy","Disbursal",day),row(4,"Friend","Swiggy transfer",day,1000,"debit"),
              row(5,"Friend","Swiggy settlement","2026-11-27T12:00:00",1050),
              row(6,"Friend","Swiggy settlement","2026-11-27T12:00:01",1050)]
        a=assess(p,rows,FETCH,C)
        self.assertEqual(a["categories"],dict(OWN_TRANSFER=1000,REFUND=1000,LOAN_CREDIT=1000,CIRCULAR=1050,WORK_INCOME=1050))
        self.assertEqual(a["flags"]["Circular money"],"HIGH")

    def test_slider_and_deferral(self):
        p,rows=self.data(1)
        a=assess(p,rows,FETCH,C)
        incomes=[0,100,150,800,2200,8000]*4
        out=simulate(a,incomes,C)
        balance=0
        for i,w in enumerate(out["weeks"]):
            self.assertLessEqual(w["pay"],min(a["baseline"],C["pay_pct"]*incomes[i]))
            self.assertAlmostEqual(w["pay"]+w["short"],a["baseline"])
            balance=balance*(1+C["annual_rate"]/C["weeks_per_year"])+w["short"]
            self.assertAlmostEqual(balance,w["balance"])
            self.assertLessEqual(sum(t["paused"] for t in out["weeks"][max(0,i-11):i+1]),2)
        self.assertTrue(out["restructure"])
        self.assertEqual(out["extension"],8)
        self.assertEqual(simulate(a,[10000],C)["extension"],0)

    def test_config(self):
        p,rows=self.data(1)
        cfg=copy.deepcopy(C)
        cfg["weekly_cap"]/=2
        cfg["version"]="test_version"
        changed=assess(p,rows,FETCH,cfg)
        self.assertLess(changed["maximum"],GOLDEN[0][1])
        self.assertEqual(changed["version"],"test_version")
        self.assertIn(C["version"],self.client.get("/step/1",follow_redirects=True).get_data(as_text=True))

    def test_worker_dashboard_requires_completed_fetch(self):
        client=self.client
        welcome=client.get("/").get_data(as_text=True)
        self.assertIn("Show your",welcome)
        self.assertIn('href="/step/1"',welcome)
        otp=client.get("/step/1").get_data(as_text=True)
        self.assertIn("Log in to Income Passport",otp)
        self.assertIn('id="phone"',otp)
        self.assertNotIn('id="sidebar"',welcome)
        self.assertNotIn("Verified work income",welcome)
        self.assertTrue(client.get("/step/6").location.endswith("/step/1"))
        client.post("/step/1",data={"action":"phone","phone":"9876543210"})
        client.post("/step/1",data={"otp":"123456"})
        self.assertTrue(client.get("/step/6").location.endswith("/step/2"))
        client.post("/step/2",data={"pan":"BXRPS1234K"})
        self.assertTrue(client.get("/step/6").location.endswith("/step/3"))
        client.post("/step/3",data={"agree":"yes"})
        for route in ("/","/step/6","/step/10"):
            self.assertTrue(client.get(route).location.endswith("/step/4"))
        self.assertEqual(client.get("/qr").status_code,403)
        self.assertEqual(client.get("/preview?income=100").status_code,403)
        self.assertNotIn('id="sidebar"',client.get("/step/4").get_data(as_text=True))
        breakdown_response=client.post("/step/4",follow_redirects=True)
        breakdown=breakdown_response.get_data(as_text=True)
        self.assertEqual(breakdown_response.request.path,"/step/5")
        self.assertIn("What counts as work income",breakdown)
        self.assertNotIn("Overview",breakdown)
        self.assertNotIn('href="/step/0"',breakdown)
        self.assertNotIn("VERIFICATION",breakdown)
        self.assertNotIn("Get started",breakdown)
        self.assertTrue(client.get("/").location.endswith("/step/5"))
        cost=client.get("/step/9").get_data(as_text=True)
        self.assertIn("Sample terms. Final terms are set by the lender.",cost)
        self.assertIn("How we worked this out",cost)
        self.assertIn("Weekly payment breakdown",cost)
        self.assertIn("Share my Income Passport",cost)
        self.assertNotIn("Annual interest rate",cost)
        self.assertNotIn('class="kpi"',cost)
        share=client.get("/step/10").get_data(as_text=True)
        self.assertIn("What the lender can review",share)
        self.assertIn('id="sharelink"',share)
        self.assertNotIn('class="kpi"',share)
        passport=client.get("/step/6").get_data(as_text=True)
        self.assertIn("How your Stability Score is calculated",passport)
        self.assertEqual(passport.count('class="working"'),5)
        self.assertEqual(passport.count('class="score-factor"'),5)
        self.assertIn("Steadier weekly payouts earn more points.",passport)
        self.assertIn("full-precision points",passport)
        returning=app.test_client()
        returning.post("/step/1",data={"action":"phone","phone":"9876543210"})
        self.assertEqual(returning.post("/step/1",data={"otp":"000000"}).status_code,400)
        logged_in=returning.post("/step/1",data={"otp":"123456"},follow_redirects=True)
        self.assertEqual(logged_in.request.path,"/step/2")
        self.assertTrue(returning.get("/step/10").location.endswith("/step/2"))
        returning.post("/step/2",data={"pan":"BXRPS1234K"})
        self.assertTrue(returning.get("/").location.endswith("/step/3"))
        returning.post("/step/3",data={"agree":"yes"})
        self.assertTrue(returning.get("/").location.endswith("/step/4"))
        returning_breakdown=returning.post("/step/4",follow_redirects=True)
        self.assertEqual(returning_breakdown.request.path,"/step/5")
        self.assertIn('id="phone"',returning.get("/step/1").get_data(as_text=True))
        self.assertTrue(returning.get("/step/6").location.endswith("/step/1"))
        # Consent expiry restarts at consent and requires a new fetch.
        self.db.execute("UPDATE consents SET expires='2000-01-01'")
        self.db.commit()
        self.assertTrue(client.get("/step/6").location.endswith("/step/3"))
        client.post("/step/3",data={"agree":"yes"})
        self.assertTrue(client.get("/step/6").location.endswith("/step/4"))

    def test_demo_identity_bypass_keeps_identity_screens_and_consent_gate(self):
        app.config["BYPASS_IDENTITY_CHECKS"]=True
        client=app.test_client()
        welcome=client.get("/")
        self.assertEqual(welcome.status_code,200)
        self.assertIn(b'href="/step/1"',welcome.data)
        mobile=client.get("/step/1")
        self.assertEqual(mobile.status_code,200)
        self.assertIn(b'id="phone"',mobile.data)
        self.assertNotIn(b'id="otp"',mobile.data)
        self.assertTrue(client.post("/step/1",data={"action":"phone","phone":"not a number"}).location.endswith("/step/2"))
        pan=client.get("/step/2")
        self.assertEqual(pan.status_code,200)
        self.assertIn(b'id="pan"',pan.data)
        self.assertTrue(client.post("/step/2",data={"pan":"not a PAN"}).location.endswith("/step/3"))
        self.assertEqual(client.get("/step/3").status_code,200)
        self.assertTrue(client.post("/step/3",data={"agree":"yes"}).location.endswith("/step/4"))
        completed=client.post("/step/4",follow_redirects=True)
        self.assertEqual(completed.request.path,"/step/5")

    def test_login_form_origin_policy(self):
        origin="http://127.0.0.1:5051"
        page=self.client.get("/step/1",base_url=origin)
        self.assertEqual(page.headers["Referrer-Policy"],"same-origin")
        for source,expected in [(origin,400),("null",403),("https://another.example",403)]:
            response=self.client.post("/step/1",base_url=origin,headers={"Origin":source},
                                      data={"action":"phone","phone":"invalid"})
            self.assertEqual(response.status_code,expected)

    def test_end_to_end(self):
        client=self.client
        client.get("/?presenter=1")
        self.assertEqual(client.get("/step/10").status_code,302)
        self.assertEqual(client.post("/step/1",data={"action":"phone","phone":"123"}).status_code,400)
        client.post("/step/1",data={"action":"phone","phone":"9876543210"})
        self.assertEqual(client.post("/step/1",data={"otp":"999999"}).status_code,400)
        client.post("/step/1",data={"otp":"123456"})
        self.assertEqual(client.post("/step/2",data={"pan":"ABCDE1234F"}).status_code,400)
        client.post("/step/2",data={"pan":"BXRPS1234K"})
        self.assertEqual(client.post("/step/3").status_code,400)
        client.post("/step/3",data={"agree":"yes"})
        for pid in range(1,7):
            client.post("/presenter",data={"profile":pid})
            for step in range(4,10):
                if step==8 and GOLDEN[pid-1][2]:
                    self.assertEqual(client.get("/preview?income=nan").status_code,400)
                    self.assertEqual(client.get("/preview?income=100").json["weeks"][0]["pay"],0)
                page=client.post(f"/step/{step}",data={"income":1000},follow_redirects=True)
                self.assertEqual(page.status_code,200)
            token=re.search(r'/lender/([A-Za-z0-9_-]+)',page.get_data(as_text=True)).group(1)
            lender=app.test_client()
            self.assertEqual(lender.get('/lender/'+token).status_code,200)
            self.assertIn(b'<svg',client.get('/qr').data)
            self.assertEqual(lender.post('/lender/'+token).status_code,405)
            if pid==6:
                client.post('/revoke')
                self.assertEqual(lender.get('/lender/'+token).status_code,410)
                self.assertEqual(client.get('/preview?income=100').status_code,403)

if __name__=="__main__": unittest.main()

