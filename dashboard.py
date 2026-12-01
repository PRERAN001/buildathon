"""Presentation models. Assessment values always come from the shared engine."""
from datetime import date, timedelta
from urllib.parse import urlencode
from engine import simulate


def money(value):
    if value is None:
        return "Unavailable"
    digits = str(round(abs(value)))
    head, tail = digits[:-3], digits[-3:]
    parts = []
    while head:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ("−" if value < 0 else "") + "₹" + ",".join(parts + [tail])


def amount(value):
    return (money(value), value)


def table(title, columns, rows, filter_label):
    return dict(title=title, columns=columns, rows=rows, filter_label=filter_label,
                groups=sorted({group for group, _ in rows}))


def dashboard(n, a, c, presenter_rows=()):
    # Public sample and lender links remain within their own data boundary.
    def source(page, group="", query=""):
        path = "" if n < 4 or n == 11 or page == n else f"/step/{page}"
        params = {k:v for k,v in (("group",group),("q",query)) if v}
        return path + ("?" + urlencode(params) if params else "?") + "#records"

    def card(title, value, explanation, page, group="", query=""):
        return dict(title=title,value=value,explanation=explanation,href=source(page,group,query))

    w = c["window_weeks"]
    monthly_formula = f"Verified income ÷ {w} weeks × {c['monthly_multiplier']}."
    income_cards = [
        card("Verified work income",money(a["total"]),"Sum of recognised platform payouts.",5,"Work income"),
        card("Monthly income",money(a["monthly"]),monthly_formula,5,"Work income"),
        card("Estimated take-home",money(a["net"]),"Work income − fuel − loan and vehicle debits.",5,"Take-home inputs"),
    ]
    unavailable = "Pending review" if a["blocked"] else "More history needed"
    first = money(a["first"]) if a["first"] is not None else unavailable
    maximum = money(a["maximum"]) if a["maximum"] is not None else unavailable
    score_card = card("Stability Score",str(a["score"])+" / 100" if a["score"] is not None else "More history needed","Rounded sum of five stability components.",6,"Component")
    limit_card = card("First loan",first,f"Maximum limit capped at {money(c['first_cap'])}.",7,"Limit","First loan")
    max_card = card("Maximum limit",maximum,f"Lower ceiling × tier, rounded down to {money(c['round_to'])}.",7,"Limit","Maximum limit")
    baseline = card("Weekly instalment",money(a["baseline"]) if a["first"] else "Unavailable","First loan divided by the weekly annuity factor.",9)
    start = date.fromisoformat(a["start"])
    weeks = [((start+timedelta(weeks=i)).strftime("%d %b"),v) for i,v in enumerate(a["weekly"])]
    cards=income_cards
    rows=[]
    if n <= 5:
        transactions = sorted(a["entries"] + a["debit_entries"],key=lambda r:r["date"],reverse=True)
        for r in transactions:
            group = r["category"].replace("_"," ").capitalize()
            rows.append((group,[r["date"],r["party"],r["note"],group,amount(r["amount"])]))
        details=table("Statement transactions",["Date","Counterparty","Narration","Classification","Amount"],rows,"Classification")
        details["groups"] += ["All credits","Take-home inputs"]
        if n==5:
            cards=[card("Raw credits",money(a["raw"]),"Sum of all credits in the scoring window.",5,"All credits"),*income_cards]
    elif n==6:
        formulas=[
            f"{c['weights'][0]} × max(0, 1 − weekly standard deviation ÷ mean)",
            f"{c['weights'][1]} × active weeks ÷ {w}",
            f"{c['weights'][2]} × min(1, low week ÷ median ÷ {c['resilience_target']})",
            f"{c['weights'][3]} × verified months ÷ {c['history_months']} (capped)",
            f"{c['weights'][4]} × clamp((recent/prior median − {c['trend_floor']}) ÷ {c['trend_span']}, 0, 1)"
        ]
        for (name,points),weight,rule in zip(a["components"].items(),c["weights"],formulas):
            rows.append(("Component",[name,"Component",(f"{points:.2f} / {weight}",points),rule]))
        rows.extend([("History",["Active weeks","History",a["active"],"Weeks with a verified payout"]),
                     ("History",["Verified months","History",a["months"],"Calendar months with verified work income"])])
        details=table("Score calculation",["Factor","Type","Result","Calculation"],rows,"Type")
        cards=[score_card,card("Active weeks",a["active"],"Count of weeks with a verified payout.",6,"History","Active weeks"),income_cards[1]]
    elif n==7:
        values=[
            ("Income","Conservative weekly income",a["low"],"Third-lowest weekly income"),
            ("Income","Existing weekly obligations",a["obligations"],"EMI debits ÷ scoring weeks"),
            ("Capacity","Weekly repayment cap",a["cap"],f"{c['weekly_cap']:.0%} × low week − obligations, floored at zero"),
            ("Capacity","Loan by weekly cap",a["by_cap"],"Weekly cap × weekly annuity factor"),
            ("Capacity","Loan by income",a["monthly"]*c["income_multiple"],f"Monthly income × {c['income_multiple']}"),
            ("Limit","Maximum limit",a["maximum"],max_card["explanation"]),
            ("Limit","First loan",a["first"],limit_card["explanation"])]
        rows=[(group,[label,group,amount(v) if v is not None else unavailable,rule]) for group,label,v,rule in values]
        details=table("Limit calculation",["Factor","Type","Amount","Calculation"],rows,"Type")
        cards=[limit_card,max_card,card("Weekly repayment cap",money(a["cap"]),values[2][3],7,"Capacity","Weekly repayment cap")]
    elif n==8:
        if a["first"]:
            for label,earnings in weeks:
                scenario=simulate(a,[earnings],c)
                week=scenario["weeks"][0]
                group="Paused" if week["paused"] else "Reduced" if week["short"] else "Normal"
                rows.append((group,[label,amount(earnings),group,amount(week["pay"]),amount(week["short"]),scenario["extension"]]))
        details=table("Single-week repayment examples",["Week starting","Recorded income","Outcome","Pay now","Deferred","Extra weeks"],rows,"Outcome")
        cards=[baseline,card("Pause threshold",money(a["median"]*c["pause_pct"]),f"{c['pause_pct']:.0%} of median weekly work income.",5,"Work income"),limit_card]
    elif n==9:
        if a["first"]:
            balance=a["first"]
            for week in range(1,c["weeks"]+1):
                interest=balance*c["annual_rate"]/c["weeks_per_year"]
                principal=a["baseline"]-interest
                balance=max(0,balance-principal)
                rows.append(("Weekly payment",[week,"Weekly payment",amount(principal),amount(interest),amount(a["baseline"]),amount(balance)]))
            rows.append(("Fee",[0,"Fee",amount(0),amount(0),amount(a["first"]*c["fee"]),amount(a["first"])]))
        details=table("Weekly payment breakdown",["Week","Type","Principal","Interest","Payment","Remaining principal"],rows,"Type")
        cards=[limit_card,card("Normal total",money(a["normal"]) if a["first"] else "Unavailable","Sum of scheduled payments + processing fee.",9),
               card("Full-extension total",money(a["worst"]) if a["first"] else "Unavailable",f"Scheduled payments × (1 + weekly rate)^{c['max_extension']} + fee.",9)]
    elif n in (10,11):
        cards=[income_cards[1],score_card,limit_card,baseline]
        rows=[
            ("Income",["Verified work income","Income",amount(a["total"]),"Sum of recognised weekly payouts"]),
            ("Income",["Monthly income","Income",amount(a["monthly"]),monthly_formula]),
            ("Score",["Stability Score","Score",score_card["value"],score_card["explanation"]]),
            ("Limit",["First loan","Limit",first,limit_card["explanation"]]),
            ("Limit",["Maximum limit","Limit",maximum,max_card["explanation"]]),
            ("Repayment",["Weekly instalment","Repayment",baseline["value"],baseline["explanation"]])]
        for name,value in a["components"].items():
            rows.append(("Score",[name,"Score",(f"{value:.2f}",value),"Contribution to the Stability Score"]))
        for day,value in weeks:
            rows.append(("Week",[day,"Week",amount(value),"Sum of work payouts for this week"]))
        for platform,value in a["platforms"].items():
            rows.append(("Platform",[platform,"Platform",amount(value),"Sum of verified payouts from this platform"]))
        if n==11:
            for item,group in zip(cards,["Income","Score","Limit","Repayment"]):
                item["href"]=source(11,group,item["title"])
        details=table("Shared passport figures",["Figure","Section","Value","Calculation"],rows,"Section")
    else:
        for p,profile_result in presenter_rows:
            band=profile_result["band"] or "Insufficient history"
            rows.append((band,[p["name"],p["kind"],band,amount(profile_result["total"]),profile_result["score"] if profile_result["score"] is not None else "—",money(profile_result["maximum"]) if profile_result["maximum"] is not None else "Unavailable","Pending review" if profile_result["blocked"] else "Clear"]))
        details=table("Demo profile comparison",["Worker","Profile","Band","Verified income","Score","Maximum limit","Review"],rows,"Band")
        details["groups"] += ["Scored profiles","Pending review"]
        cards=[card("Demo profiles",len(rows),"Count of seeded worker identities.",12),
               card("Scored profiles",sum(v["score"] is not None for _,v in presenter_rows),"Workers passing both history gates.",12,"Scored profiles"),
               card("Pending review",sum(v["blocked"] for _,v in presenter_rows),"Profiles with a high-severity flag.",12,"Pending review")]
    if n<=5:
        # Membership is based on the classified credit/debit, independent of displayed labels.
        details["tags"] = []
        for row in transactions:
            cat=row["category"]
            tags=[]
            if cat not in ("FUEL","EMI","OTHER_DEBIT"):
                tags.append("All credits")
            if cat in ("WORK_INCOME","FUEL","EMI"):
                tags.append("Take-home inputs")
            tags.append(row.get("platform") or "")
            tags.append("Week " + str((date.fromisoformat(row["date"])-start).days//7 + 1))
            details["tags"].append(tags)
    elif n==12:
        details["tags"] = [[label for label,ok in (("Scored profiles",v["score"] is not None),("Pending review",v["blocked"])) if ok] for _,v in presenter_rows]
    bars = []
    chart_title = ""
    if n==6 and a["components"]:
        chart_title = "Score contributions"
        bars = [(name,value,f"{value:.2f} points",source(6,"Component",name)) for name,value in a["components"].items()]
    elif n==7:
        chart_title = "Loan sizing"
        bars = [(name,value,money(value),source(7,"",name)) for _,name,value,_ in values if name in ("Loan by weekly cap","Loan by income","Maximum limit","First loan") and value is not None]
    elif n==9 and a["first"]:
        chart_title = "Illustrative borrowing costs"
        bars = [("Principal",a["first"],money(a["first"]),source(7,"Limit","First loan")),
                ("Normal interest",a["baseline"]*c["weeks"]-a["first"],money(a["baseline"]*c["weeks"]-a["first"]),source(9,"Instalment")),
                ("Processing fee",a["first"]*c["fee"],money(a["first"]*c["fee"]),source(9,"Fee"))]
    elif n==12:
        chart_title = "Verified income by demo worker"
        bars = [(p["name"],v["total"],money(v["total"]),source(12,"",p["name"])) for p,v in presenter_rows]
    return dict(cards=cards,table=details,weeks=weeks,bars=bars,chart_title=chart_title)

