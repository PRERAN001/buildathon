"""Deterministic assessment. All money inputs are INR, with bank records stored in paise."""
from calendar import monthrange
from collections import Counter
from datetime import date, datetime, timedelta
from statistics import mean, median, pstdev


def months_back(day, count):
    year, month = divmod(day.year * 12 + day.month - 1 - count, 12)
    return day.replace(year=year, month=month + 1, day=min(day.day, monthrange(year, month + 1)[1]))


def assess(profile, rows, fetch, c):
    end = fetch - timedelta(days=fetch.weekday())
    start = end - timedelta(weeks=c["window_weeks"])
    rows = sorted((r for r in rows if months_back(fetch,c["history_months"]).isoformat() <= r["ts"][:10] < fetch.isoformat()),
                  key=lambda r: (r["ts"], r["paise"], r["id"]))
    debits = [r for r in rows if r["direction"] == "debit"]
    weekly = [0] * c["window_weeks"]
    categories, platforms = Counter(), Counter()
    flags, history, entries = {}, [], []
    debit_entries = []
    fuel = emi = round_count = work_count = 0
    for r in rows:
        day = date.fromisoformat(r["ts"][:10])
        inside = start <= day < end
        party, note = r["party"].casefold(), r["note"].casefold()
        amount = r["paise"] / 100
        if r["direction"] == "debit":
            category = "OTHER_DEBIT"
            if inside and any(s in note for s in c["emi_words"]):
                category = "EMI"
                emi += amount
            elif inside and any(s in note for s in c["fuel_words"]):
                category = "FUEL"
                fuel += amount
            if inside:
                debit_entries.append(dict(date=day.isoformat(),party=r["party"],note=r["note"],category=category,amount=amount))
            continue
        platform = next((p for p in c["platforms"] if p.casefold() in party+" "+note), None)
        circ = any(d["party"].casefold()==party and
                   timedelta(0) < datetime.fromisoformat(r["ts"])-datetime.fromisoformat(d["ts"]) <= timedelta(hours=c["circular_hours"]) and
                   abs(r["paise"]-d["paise"]) <= d["paise"]*c["tolerance"] for d in debits)
        if party in (profile["name"].casefold(), profile["alias"].casefold()):
            category = "OWN_TRANSFER"
            if inside: flags["Own-account inflow"] = "Info"
        elif any(s in note for s in c["refunds"]): category = "REFUND"
        elif any(s.casefold() in note+" "+party for s in c["lenders"]+c["loan_words"]): category = "LOAN_CREDIT"
        elif platform: category = "WORK_INCOME"
        else: category = "OTHER"
        if circ:
            if inside: flags["Circular money"] = "HIGH"
            if category == "WORK_INCOME": category = "CIRCULAR"
        if category == "WORK_INCOME":
            history.append(day)
            if inside:
                weekly[(day-start).days//7] += amount
                platforms[platform] += amount
                work_count += 1
                round_count += amount % c["round_unit"] == 0
        if inside:
            categories[category] += amount
            entries.append(dict(date=day.isoformat(),party=r["party"],note=r["note"],category=category,amount=amount,platform=platform if category=="WORK_INCOME" else None))
    total, active, med = sum(weekly), sum(x>0 for x in weekly), median(weekly)
    # Count calendar months containing verified credits within the fetched statement.
    months = len({(d.year,d.month) for d in history})
    months = min(months,c["history_months"])
    has_history = bool(history and history[0] <= months_back(fetch,c["min_months"]))
    low = sorted(weekly)[c["low_rank"]-1]
    if not total: flags["No recognised source"] = "HIGH"
    elif weekly[-1] > total*c["dressing_pct"]: flags["Window dressing"] = "HIGH"
    if work_count and round_count > work_count*c["round_majority"]: flags["Round-amount payouts"] = "MEDIUM"
    components, score, band, tier = {}, None, None, None
    recent=c["recent"]
    avg=mean(weekly)
    deviation=pstdev(weekly)
    prior=median(weekly[:-recent])
    latest=median(weekly[-recent:])
    ratio=latest/prior if prior else (1 if latest else 0)
    if active >= c["min_active"] and has_history:
        factors = [max(0,1-deviation/avg),active/len(weekly),
                   min(1,low/med/c["resilience_target"]) if med else 0,months/c["history_months"],
                   max(0,min(1,(ratio-c["trend_floor"])/c["trend_span"]))]
        components = dict(zip(["Consistency","Activity","Resilience","Tenure","Trend"],[a*b for a,b in zip(c["weights"],factors)]))
        score = round(sum(components.values()))
        idx = sum(score < boundary for boundary in c["bands"])
        band = ["Very stable","Stable","Moderate","Unstable"][idx]
        tier = c["tier"][idx]
    obligations = emi/len(weekly)
    cap = max(0,c["weekly_cap"]*low-obligations)
    rate = c["annual_rate"]/c["weeks_per_year"]
    annuity = (1-(1+rate)**-c["weeks"])/rate if rate else c["weeks"]
    monthly = mean(weekly)*c["monthly_multiplier"]
    blocked = "HIGH" in flags.values()
    maximum = None if blocked or tier is None else int(min(cap*annuity,monthly*c["income_multiple"])*tier//c["round_to"])*c["round_to"]
    first = min(maximum,c["first_cap"]) if maximum is not None else None
    base = first/annuity if first else 0
    normal = base*c["weeks"] + (first or 0)*c["fee"]
    # Upper cost bound for a full extension: shift the entire schedule by the extension.
    worst = base*c["weeks"]*(1+rate)**c["max_extension"] + (first or 0)*c["fee"]
    statement_weeks = len({date.fromisoformat(r["ts"][:10]).isocalendar()[:2] for r in rows})
    return dict(average=avg,deviation=deviation,prior_median=prior,recent_median=latest,trend_ratio=ratio,has_history=has_history,annuity=annuity,statement_weeks=statement_weeks, full_history=months >= c["history_months"], by_cap=cap*annuity, tier=tier, version=c["version"],weekly=weekly,raw=sum(categories.values()),total=total,monthly=monthly,net=total-fuel-emi,
                fuel=fuel,emi=emi,active=active,months=months,low=low,median=med,cap=cap,obligations=obligations,
                components=components,score=score,band=band,flags=flags,blocked=blocked,maximum=maximum,first=first,
                baseline=base,normal=normal,worst=worst,platforms=dict(platforms),categories=dict(categories),entries=entries,debit_entries=debit_entries,
                start=start.isoformat(),end=(end-timedelta(days=1)).isoformat())


def simulate(a, incomes, c):
    rate = c["annual_rate"]/c["weeks_per_year"]
    balance, pauses, result = 0, [], []
    for week,income in enumerate(incomes):
        pauses = [p for p in pauses if week-p < c["window_weeks"]]
        paused = income < c["pause_pct"]*a["median"] and len(pauses)<c["max_pauses"]
        if paused: pauses.append(week)
        pay = 0 if paused else min(a["baseline"],c["pay_pct"]*income)
        short = a["baseline"]-pay
        balance = balance*(1+rate)+short
        result.append(dict(income=income,pay=pay,short=short,balance=balance,paused=paused))
    # Normal scheduled payments resume after the selected weeks.
    outstanding = balance*(1+rate)**max(0,c["weeks"]-len(incomes))
    extension = 0
    while outstanding > 0.000001 and extension<c["max_extension"]:
        outstanding = max(0,outstanding*(1+rate)-a["baseline"])
        extension += 1
    return dict(weeks=result,extension=extension,restructure=outstanding>0.000001)

