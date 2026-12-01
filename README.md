# Income Passport

Run the mocked worker and lender flows locally with Python 3.11 or later.

```powershell
python -m pip install -r requirements.txt
python app.py
```

Open [the worker flow](http://127.0.0.1:5050/) or [presenter mode](http://127.0.0.1:5050/?presenter=1). Use any fictional Indian mobile number beginning with 6–9, the fixed OTP `123456`, and Rahul’s demo PAN `BXRPS1234K`. The PAN screen lists all six mock identities. Presenter mode exposes the profile picker after bank consent.

For a phone-scanned QR demo on the same trusted network, start with `python app.py --host 0.0.0.0` and open the worker flow using the computer’s LAN address. The QR encodes the origin used to open the app. A loopback URL works on the host computer only.

## Dashboard

The initial screen is mobile OTP login. Every fresh login continues through PAN verification, bank consent and statement fetch, including previously used and seeded demo numbers. Opening the mobile login page explicitly starts a fresh login for a completed session. After fetch confirmation, the workspace sidebar opens the reporting modules independently. A returning verified session opens its overview. Revoked or expired consent closes access and requires renewed consent and a new fetch. The worker and lender passports show the same five score definitions, formulas, numerical substitutions and final rounded sum.

Click a summary figure to inspect its source. Use the table search, classification filter and sortable column headings to explore records. The income chart can switch between line and bar, and the platform or credit composition chart shows proportional shares. The read-only lender page supports drill-down into shared aggregates.

See [the page and figure checklist](PAGE_CHECKLIST.md) for the source-to-view mapping, seeded reference values and interaction checks.

## Storage and calculations

The app creates `income_passport.sqlite3` on first start. The fixed-seed generator populates six worker identities, their bank statements, and sample completed journeys with consent and share records. New sessions persist in the same database. Worker and lender pages call the same deterministic assessment functions. A revoked or expired consent invalidates its share link.

The mock statement fetch date is 30 November 2026. Assessments use the preceding 12 complete Monday–Sunday weeks. Bank amounts are stored in paise. Net income covers the scoring window. Monthly income uses the specified 4.33 multiplier. Detected EMI debits over the window are averaged per week. Verified history counts calendar months containing work income, capped at six. The two-month gate separately checks elapsed history.

All scoring and loan parameters are in `config.json`. The explicit zero tier factor for Unstable produces a zero limit. The cost card includes the processing fee once. Its worst-case upper bound shifts the full instalment schedule by eight weeks at the weekly rate. The slider models one hypothetical week followed by normal instalments. The repayment engine also supports sequences of bad weeks.

Mock consent lasts 30 days from issuance. Switching presenter profiles simulates that worker’s onboarding and invalidates the prior share. English, Hindi and Kannada labels are available on the welcome screen.

## Verification

```powershell
python -m unittest -v
```

Tests create isolated SQLite databases. They cover frozen outputs for all six profiles, order invariance, score sensitivity, steadiness, data gates, classification precedence, fraud boundaries, rolling payment pauses, deferred interest, configuration changes and the end-to-end worker and lender flows.

