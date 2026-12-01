import io
import math
import os
import time
from dotenv import load_dotenv
import verification
import re
import secrets
from datetime import date, datetime, timedelta, timezone


import qrcode
import qrcode.image.svg
from flask import Flask, abort, g, make_response, redirect, render_template, request, url_for
from database import CONFIG as C, DB, connect, initialize
from engine import assess, simulate
from dashboard import dashboard, money

load_dotenv(DB.parent/".env")
app = Flask(__name__)
app.config["VERIFICATION_MODE"]=os.getenv("VERIFICATION_MODE","live").strip().lower()
if app.config["VERIFICATION_MODE"] not in ("live","demo"):
    raise ValueError("VERIFICATION_MODE must be live or demo")
bypass_identity_setting=os.getenv("BYPASS_IDENTITY_CHECKS","0").strip()
if bypass_identity_setting not in ("0","1"):
    raise ValueError("BYPASS_IDENTITY_CHECKS must be 0 or 1")
app.config["BYPASS_IDENTITY_CHECKS"]=bypass_identity_setting=="1"
if app.config["BYPASS_IDENTITY_CHECKS"] and app.config["VERIFICATION_MODE"]!="demo":
    raise ValueError("BYPASS_IDENTITY_CHECKS is available only in demo mode")
for key in ("TWILIO_ACCOUNT_SID","TWILIO_AUTH_TOKEN","TWILIO_VERIFY_SERVICE_SID","BULKPE_API_KEY"):
    app.config[key]=os.getenv(key,"").strip()
app.config.update(DATABASE=DB, MAX_CONTENT_LENGTH=8192)
STEPS = ["Welcome","Mobile OTP","PAN check","Bank consent","Fetch statement","Income breakdown","Income Passport","Safe loan limit","Bad-week preview","Cost card","Share passport"]

def load_component_guide():
    sections = {}
    for line in (DB.parent / "COMPONENT_GUIDE.md").read_text(encoding="utf8").splitlines():
        if line.startswith("## "):
            terms = []
            sections[line[3:]] = terms
        elif line.startswith("- **"):
            label, meaning = line[4:].split("** — ", 1)
            terms.append((label, meaning))
    return sections

app.jinja_env.globals["component_guide"] = load_component_guide()

def now(): return datetime.now(timezone.utc)

@app.before_request
def context():
    if request.method=="POST" and request.headers.get("Origin") and request.headers["Origin"]!=request.host_url.rstrip("/"):
        abort(403)
    g.db = connect(app.config["DATABASE"])
    g.sid = request.cookies.get("passport_session","")
    g.j = one("SELECT * FROM journeys WHERE id=?",g.sid)
    if not g.j and request.endpoint in ("step","presenter"):
        start_login(request.args.get("presenter")=="1")
def start_login(presenter):
    g.sid=secrets.token_urlsafe(32)
    run("INSERT INTO journeys(id,presenter) VALUES(?,?)",g.sid,int(presenter))
    g.db.commit()
    g.j=one("SELECT * FROM journeys WHERE id=?",g.sid)

@app.teardown_request
def close(_):
    if "db" in g: g.db.close()

@app.after_request
def headers(resp):
    if g.get("j") and request.cookies.get("passport_session") != g.sid:
        resp.set_cookie("passport_session",g.sid,httponly=True,samesite="Lax",secure=request.is_secure)
    resp.headers["Cache-Control"]="no-store"
    resp.headers["Referrer-Policy"]="same-origin"
    return resp

def one(sql,*args): return g.db.execute(sql,args).fetchone()
def run(sql,*args): return g.db.execute(sql,args)
def consent(): return one("SELECT * FROM consents WHERE journey=? ORDER BY id DESC LIMIT 1",g.sid)
def valid(co): return co and not co["revoked"] and co["expires"] > now().isoformat()
def identity():
    return one("SELECT * FROM identity_checks WHERE journey=?",g.sid)

def live():
    return app.config["VERIFICATION_MODE"] == "live"

def bypass_identity_checks():
    return app.config["BYPASS_IDENTITY_CHECKS"] and not live()

def onboarding_step(co):
    if not g.j or not g.j["otp_ok"]: return 1
    if live():
        receipt=identity()
        if not receipt or receipt["otp_provider"]!="twilio": return 1
        if receipt["pan_provider"]!="bulkpe": return 2
    if not g.j["kyc"]: return 2
    if not valid(co) or co["profile"] != g.j["kyc"]: return 3
    if g.j["stage"] < 5: return 4
    return None

def profile(pid): return one("SELECT * FROM profiles WHERE id=?",pid)
def result(p): return assess(p,run("SELECT * FROM bank_tx WHERE profile=?",p["id"]),date.fromisoformat(p["fetch"]),C)
def go(n): return redirect(url_for("step",n=n) if n else "/")
def advance(n):
    run("UPDATE journeys SET stage=max(stage,?) WHERE id=?",n,g.sid)
    g.db.commit()
    return go(n)
def issue(pid):
    stamp=now()
    run("INSERT INTO consents(journey,profile,bank,data_type,purpose,months,issued,expires) VALUES(?,?,?,?,?,?,?,?)",
        g.sid,pid,"Demo Savings Bank","Bank transactions","Verify work income and simulate a safe loan",C["history_months"],stamp.isoformat(),(stamp+timedelta(days=C["consent_days"])).isoformat())
def share_link(co):
    run("INSERT OR IGNORE INTO shares VALUES(?,?)",secrets.token_urlsafe(24),co["id"])
    token=one("SELECT token FROM shares WHERE consent=?",co["id"])["token"]
    return url_for("lender",token=token,_external=True)

app.add_template_filter(money,"money")

@app.route("/",defaults={"n":0},methods=["GET","POST"])
@app.route("/step/<int:n>",methods=["GET","POST"])
def step(n):
    if n>=len(STEPS): abort(404)
    if request.method=="POST": run("BEGIN IMMEDIATE"); g.j=one("SELECT * FROM journeys WHERE id=?",g.sid)
    if n==0 and request.args.get("presenter")=="1":
        run("UPDATE journeys SET presenter=1 WHERE id=?",g.sid)
        g.db.commit()
    co=consent()
    pending=onboarding_step(co)
    if n==1 and not pending and request.method=="GET":
        start_login(g.j["presenter"])
        co=None
        pending=1
    if pending and n>pending: return go(pending)
    if not pending and 1<=n<=4: return go(0)
    if n==0 and pending==1 and not g.j["phone"]:
        return render_template("welcome_overview.html",a=result(profile(1)),c=C)
    if n==0 and pending: return go(pending)
    if n==0: return go(5)
    p=profile(g.j["kyc"]) if g.j["kyc"] else None
    a=result(p) if n==4 or not pending else {}
    error=None
    status=400
    if request.method=="POST":
        f=request.form
        if n==0: return advance(1) if pending else go(0)
        if n in (1,2):
            try:
                if n==1 and f.get("action")=="phone":
                    phone=f.get("phone","").strip()
                    if bypass_identity_checks():
                        run("DELETE FROM identity_checks WHERE journey=?",g.sid)
                        run("UPDATE journeys SET phone=NULL,otp_ok=1,kyc=NULL,stage=1,week_income=NULL WHERE id=?",g.sid)
                        run("UPDATE consents SET revoked=1 WHERE journey=?",g.sid)
                        return advance(2)
                    if not re.fullmatch("[6-9][0-9]{9}",phone):
                        raise verification.VerificationError("Enter a 10-digit Indian mobile number starting with 6–9.")
                    challenge=None
                    if live():
                        stamp=int(time.time())
                        address=request.remote_addr or "local"
                        run("DELETE FROM sms_attempts WHERE sent_at<=?",stamp-600)
                        if one("SELECT count(*) AS n FROM sms_attempts WHERE address=?",address)["n"]>=10:
                            raise verification.VerificationError("Too many SMS requests. Try again later.",429)
                        run("DELETE FROM sms_cooldowns WHERE sent_at<=?",stamp-30)
                        if not run("INSERT OR IGNORE INTO sms_cooldowns VALUES(?,?)",phone,stamp).rowcount:
                            raise verification.VerificationError("Wait 30 seconds before requesting another SMS.",429)
                        run("INSERT INTO sms_attempts VALUES(?,?)",address,stamp)
                        reservation=secrets.token_hex(16)
                        run("INSERT OR REPLACE INTO identity_checks(journey,challenge) VALUES(?,?)",g.sid,reservation)
                        run("UPDATE journeys SET phone=?,otp_ok=0,kyc=NULL,stage=1,week_income=NULL WHERE id=?",phone,g.sid)
                        run("UPDATE consents SET revoked=1 WHERE journey=?",g.sid)
                        g.db.commit()
                        challenge=verification.send_code(app.config,phone)
                        run("BEGIN IMMEDIATE")
                        if not run("UPDATE identity_checks SET challenge=? WHERE journey=? AND challenge=?",challenge,g.sid,reservation).rowcount:
                            raise verification.VerificationError("A newer SMS was requested. Use the latest code.")
                        return advance(1)
                    run("INSERT OR REPLACE INTO identity_checks(journey,challenge) VALUES(?,?)",g.sid,challenge)
                    run("UPDATE journeys SET phone=?,otp_ok=0,kyc=NULL,stage=1,week_income=NULL WHERE id=?",phone,g.sid)
                    run("UPDATE consents SET revoked=1 WHERE journey=?",g.sid)
                    return advance(1)
                if n==1:
                    code=f.get("otp","").strip()
                    if live():
                        receipt=identity()
                        challenge=receipt["challenge"] if receipt else None
                        g.db.commit()
                        verification.check_code(app.config,challenge,g.j["phone"],code)
                        run("BEGIN IMMEDIATE")
                        if not run("UPDATE identity_checks SET otp_provider='twilio',challenge=NULL WHERE journey=? AND challenge=?",g.sid,challenge).rowcount:
                            raise verification.VerificationError("A newer code was requested. Enter the latest SMS code.")
                    elif not g.j["phone"] or code!="123456":
                        raise verification.VerificationError("Enter the six-digit demo OTP shown below.")
                    run("UPDATE journeys SET otp_ok=1 WHERE id=?",g.sid)
                    return advance(2)
                pan=f.get("pan","").strip().upper()
                if bypass_identity_checks():
                    selected=one("SELECT id FROM profiles ORDER BY id LIMIT 1")
                    if not selected:
                        raise RuntimeError("Identity bypass requires at least one demo profile.")
                elif not re.fullmatch("[A-Z]{5}[0-9]{4}[A-Z]",pan):
                    raise verification.VerificationError("PAN needs five letters, four digits and one letter.")
                elif live():
                    g.db.commit()
                    holder=verification.verify_pan(app.config,pan)
                    run("BEGIN IMMEDIATE")
                    receipt=identity()
                    if not receipt or receipt["otp_provider"]!="twilio" or one("SELECT phone FROM journeys WHERE id=?",g.sid)["phone"]!=g.j["phone"]:
                        return go(1)
                    run("UPDATE identity_checks SET pan_provider='bulkpe',pan_suffix=?,holder=? WHERE journey=?",pan[-4:],holder,g.sid)
                    # The AA integration supplies a labelled sample statement, independently of the verified identity.
                    selected=one("SELECT id FROM profiles ORDER BY id LIMIT 1")
                else:
                    selected=one("SELECT id FROM profiles WHERE pan=?",pan)
                    if not selected:
                        raise verification.VerificationError("PAN was not found in the mock registry. Use a listed demo PAN.")
                run("UPDATE consents SET revoked=1 WHERE journey=?",g.sid)
                run("UPDATE journeys SET kyc=?,stage=3,week_income=NULL WHERE id=?",selected["id"],g.sid)
                return advance(3)
            except verification.VerificationError as exc:
                error=str(exc)
                status=exc.status
        elif n==3:
            if f.get("agree")!="yes": error="Select the consent box to share the mock bank statement."
            else:
                if not valid(co):
                    issue(g.j["kyc"])
                    run("UPDATE journeys SET stage=4,week_income=NULL WHERE id=?",g.sid)
                return advance(4)
        elif n==4:
            run("UPDATE journeys SET stage=5 WHERE id=?",g.sid)
            g.db.commit()
            return go(5)
        elif n==8 and a["first"]:
            try:
                income=float(f.get("income",""))
                if not math.isfinite(income) or not 0<=income<=max(a["weekly"])*2: raise ValueError
            except ValueError: error="Choose an income within the slider range."
            else:
                run("UPDATE journeys SET week_income=? WHERE id=?",income,g.sid)
                return advance(9)
        elif n<10: return advance(n+1)
    if pending:
        g.j=one("SELECT * FROM journeys WHERE id=?",g.sid)
        return render_template("onboarding.html",n=n,steps=STEPS,p=p,a=a,c=C,co=co,error=error,receipt=identity(),
            profiles=run("SELECT name,pan FROM profiles ORDER BY id").fetchall() if n==2 else []), status if error else 200
    income=(g.j["week_income"] if g.j["week_income"] is not None else a.get("median",0))
    link=share_link(co) if n==10 else None
    g.db.commit()
    return render_template("app.html",n=n,steps=STEPS,p=p,a=a,c=C,co=co,error=error,d=dashboard(n,a,C),sample=p,unlocked=bool(valid(co)),
          profiles=run("SELECT * FROM profiles ORDER BY id").fetchall(),link=link,income=income,
          sim=simulate(a,[income],C) if n==8 and a["first"] else None), 400 if error else 200

@app.route("/presenter",methods=["GET","POST"])
def presenter():
    if not g.j["presenter"]: abort(403)
    co=consent()
    pending=onboarding_step(co)
    if pending and pending != 4: return go(pending)
    if request.method=="POST":
        p=profile(request.form.get("profile",""))
        if not p: abort(400)
        run("BEGIN IMMEDIATE")
        if not valid(consent()): return go(3)
        run("UPDATE consents SET revoked=1 WHERE journey=?",g.sid)
        run("UPDATE journeys SET kyc=?,stage=4,week_income=NULL WHERE id=?",p["id"],g.sid)
        issue(p["id"])
        return advance(4)
    workers=run("SELECT * FROM profiles ORDER BY id").fetchall()
    p=profile(co["profile"])
    if pending:
        return render_template("onboarding.html",n=12,steps=STEPS,p=p,c=C,co=co,profiles=workers)
    a=result(p)
    return render_template("app.html",a=a,d=dashboard(12,a,C,[(w,result(w)) for w in workers]),sample=p,unlocked=True,n=12,steps=STEPS,c=C,co=co,profiles=run("SELECT * FROM profiles").fetchall(),p=profile(co["profile"]))

@app.post("/revoke")
def revoke():
    if not g.j: abort(403)
    run("UPDATE consents SET revoked=1 WHERE journey=?",g.sid)
    run("UPDATE journeys SET stage=min(stage,3),week_income=NULL WHERE id=?",g.sid)
    g.db.commit()
    return go(3)

@app.get("/preview")
def preview():
    co=consent()
    if onboarding_step(co) is not None: abort(403)
    a=result(profile(co["profile"]))
    income=request.args.get("income",type=float)
    if not a["first"] or income is None or not math.isfinite(income) or not 0<=income<=max(a["weekly"])*2: abort(400)
    preview=simulate(a,[income],C)
    week=preview["weeks"][0]
    preview["display"]={k:money(v) for k,v in week.items() if k in ("income","pay","short")}
    return preview

@app.get("/lender/<token>")
def lender(token):
    co=one("SELECT c.* FROM consents c JOIN shares s ON s.consent=c.id WHERE s.token=?",token)
    if not valid(co): return render_template("app.html",n=13,steps=STEPS,c=C),410 if co else 404
    p=profile(co["profile"])
    a=result(p)
    return render_template("app.html",n=11,c=C,steps=STEPS,p=p,sample=p,a=a,d=dashboard(11,a,C),co=co)

@app.get("/qr")
def qr():
    co=consent()
    if onboarding_step(co) is not None: abort(403)
    link=share_link(co)
    g.db.commit()
    buf=io.BytesIO()
    qrcode.make(link,image_factory=qrcode.image.svg.SvgPathImage).save(buf)
    resp=make_response(buf.getvalue())
    resp.mimetype="image/svg+xml"
    return resp

@app.get("/welcome")
def welcome():
    return render_template("welcome_overview.html",a=result(profile(1)),c=C)

initialize()
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--host",default="127.0.0.1")
    parser.add_argument("--port",type=int,default=5050)
    args=parser.parse_args()
    app.run(host=args.host,port=args.port)

