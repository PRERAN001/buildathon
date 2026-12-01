from contextlib import closing
import json
import random
import sqlite3
import secrets
from pathlib import Path
from datetime import date, datetime, time, timedelta, timezone
from engine import months_back

ROOT = Path(__file__).parent
CONFIG = json.loads((ROOT/"config.json").read_text())
DB = ROOT/"income_passport.sqlite3"
FETCH = date(2026,11,30)
PEOPLE = [
    ("Rahul Sharma","Steady","BXRPS1234K","Swiggy","Zomato",[5980,6430,6120,6360,2400,6500,5980,6380,5850,6170,6050,6280]),
    ("Meena Rao","Seasonal","BXQPR2345L","Urban Company","Rapido",[12500,14300,8900,13200,0,15200,9600,11500,2450,0,2100,1800]),
    ("Imran Ali","Erratic","BXQPA3456M","Uber","Rapido",[0,21100,390,0,17000,510,0,170,0,16500,280,140]),
    ("Arun Kumar","New worker","BXQPK4567N","Rapido","Uber",[4200,4640,3850,4900,4740]),
    ("Vikram Singh","Inflated","BXQPS5678P","Swiggy","Zomato",[6320,6170,5800,6700,6100,6500,6040,6150,5990,6250,6380,6350]),
    ("Sonal Shah","Window-dressed","BXQPS6789Q","Uber","Rapido",[1800,2200,0,2500,2100,1900,2200,1850,2400,2300,2100,24500])
]

def connect(path=DB):
    db = sqlite3.connect(path,timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def initialize(path=DB):
    with closing(connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS profiles(id INTEGER PRIMARY KEY,name TEXT,kind TEXT,pan TEXT UNIQUE,alias TEXT,fetch TEXT);
        CREATE TABLE IF NOT EXISTS bank_tx(id INTEGER PRIMARY KEY,profile INTEGER REFERENCES profiles,ts TEXT,direction TEXT,party TEXT,note TEXT,paise INTEGER CHECK(paise>0));
        CREATE INDEX IF NOT EXISTS tx_profile ON bank_tx(profile,ts);
        CREATE TABLE IF NOT EXISTS journeys(id TEXT PRIMARY KEY,phone TEXT,otp_ok INTEGER DEFAULT 0,kyc INTEGER REFERENCES profiles,stage INTEGER DEFAULT 1,week_income REAL,presenter INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS identity_checks(journey TEXT PRIMARY KEY REFERENCES journeys,
            challenge TEXT,otp_provider TEXT,pan_provider TEXT,pan_suffix TEXT,holder TEXT);
        CREATE TABLE IF NOT EXISTS sms_attempts(address TEXT NOT NULL, sent_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS sms_cooldowns(phone TEXT PRIMARY KEY,sent_at INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS consents(id INTEGER PRIMARY KEY,journey TEXT REFERENCES journeys,profile INTEGER REFERENCES profiles,bank TEXT,data_type TEXT,purpose TEXT,months INTEGER,issued TEXT,expires TEXT,revoked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS shares(token TEXT PRIMARY KEY,consent INTEGER UNIQUE REFERENCES consents);
        """)
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT count(*) FROM profiles").fetchone()[0]:
            seed_examples(db)
            return
        rng = random.Random(714)
        for pid,(name,kind,pan,p1,p2,last) in enumerate(PEOPLE,1):
            db.execute("INSERT INTO profiles VALUES(?,?,?,?,?,?)",(pid,name,kind,pan,name+" Savings",FETCH.isoformat()))
            def add(day,direction,party,note,rupees,hour=10):
                if rupees>0:
                    db.execute("INSERT INTO bank_tx(profile,ts,direction,party,note,paise) VALUES(?,?,?,?,?,?)",
                               (pid,datetime.combine(day,time(hour)).isoformat(),direction,party,note,round(rupees*100)))
            totals = ([] if pid==4 else [rng.randint(5400,6500) for _ in range(26-len(last))])+last
            for i,value in enumerate(totals):
                day = FETCH-timedelta(weeks=len(totals)-i)
                split = round(value*rng.uniform(.45,.65))
                add(day+timedelta(days=2),"credit",p1,"Partner weekly payout",split)
                add(day+timedelta(days=4),"credit",p2,"Partner settlement",value-split)
                add(day,"debit","Indian Oil","Petrol fuel",rng.randint(320,600))
                if i%4==1: add(day,"debit","Vehicle Finance","Vehicle EMI",160 if pid==1 else 320)
                if i%3==0: add(day,"credit","Family","Household transfer",rng.randint(360,1300))
                if i%4==0: add(day,"credit","Customer","Cashless tip",85)
                if i%5==0: add(day,"credit","Wallet","Cashback",50)
                if pid==5:
                    add(day,"credit",name,"Savings transfer",2800)
                    add(day,"debit","Deepak","UPI transfer",3500)
                    add(day+timedelta(days=1),"credit","Deepak","Swiggy settlement",3500)
            if pid==5: add(FETCH-timedelta(days=5),"credit","Bajaj Finance","Loan disbursal",10000)


        seed_examples(db)


def seed_examples(db):
    """Completed mock journeys keep every entity available in a fresh database."""
    for worker in db.execute("SELECT id FROM profiles ORDER BY id").fetchall():
        pid = worker["id"]
        phone = f"90000000{pid:02d}"
        if db.execute("SELECT 1 FROM journeys WHERE phone=? AND otp_ok=1",(phone,)).fetchone():
            continue
        journey = secrets.token_urlsafe(32)
        stamp = datetime.now(timezone.utc)
        db.execute("INSERT INTO journeys(id,phone,otp_ok,kyc,stage,week_income) VALUES(?,?,?,?,?,?)",(journey,phone,1,pid,10,2400))
        co = db.execute("INSERT INTO consents(journey,profile,bank,data_type,purpose,months,issued,expires) VALUES(?,?,?,?,?,?,?,?)",
                        (journey,pid,"Demo Savings Bank","Bank transactions","Verify work income and simulate a safe loan",
                         CONFIG["history_months"],stamp.isoformat(),(stamp+timedelta(days=CONFIG["consent_days"])).isoformat()))
        db.execute("INSERT INTO shares VALUES(?,?)",(secrets.token_urlsafe(24),co.lastrowid))
