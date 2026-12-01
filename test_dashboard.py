import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from dashboard import dashboard, money
from database import CONFIG, FETCH, connect, initialize
from engine import assess


class DashboardReconciliation(unittest.TestCase):
    def test_all_profiles(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"dashboard.db"
            initialize(path)
            with closing(connect(path)) as db:
                for p in db.execute("SELECT * FROM profiles"):
                    with self.subTest(worker=p["name"]):
                        bank=list(db.execute("SELECT * FROM bank_tx WHERE profile=?",(p["id"],)))
                        a=assess(p,bank,FETCH,CONFIG)
                        income=dashboard(5,a,CONFIG)
                        pairs=list(zip(income["table"]["rows"],income["table"]["tags"]))
                        raw=sum(cells[-1][1] for (_,cells),tags in pairs if "All credits" in tags)
                        net=sum(cells[-1][1]*(1 if group=="Work income" else -1)
                                for (group,cells),tags in pairs if "Take-home inputs" in tags)
                        self.assertAlmostEqual(raw,a["raw"])
                        self.assertAlmostEqual(net,a["net"])
                        self.assertAlmostEqual(sum(a["weekly"]),sum(a["platforms"].values()))
                        self.assertEqual(income["cards"][2]["value"],money(a["monthly"]))
                        for n in (10,11):
                            view=dashboard(n,a,CONFIG)
                            self.assertEqual(view["cards"][0]["value"],money(a["monthly"]))
                            self.assertEqual(view["cards"][2]["value"],dashboard(7,a,CONFIG)["cards"][0]["value"])
                            self.assertEqual(view["cards"][3]["value"],dashboard(8,a,CONFIG)["cards"][0]["value"])
                        schedule=dashboard(9,a,CONFIG)["table"]["rows"]
                        if a["first"]:
                            self.assertAlmostEqual(sum(cells[4][1] for _,cells in schedule),a["normal"])
                            self.assertAlmostEqual(sum(cells[2][1] for _,cells in schedule),a["first"])
                        else:
                            self.assertEqual(schedule,[])

