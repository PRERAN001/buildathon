# Income Passport

Run the mocked worker and lender flows locally with Python 3.11 or later.

```powershell
python -m pip install -r requirements.txt
python app.py
```

Open [the worker flow](http://127.0.0.1:5050/) or [presenter mode](http://127.0.0.1:5050/?presenter=1). In explicit demo mode, use any fictional Indian mobile number beginning with 6–9, the fixed OTP `123456`, and Rahul’s demo PAN `BXRPS1234K`. The PAN screen lists all six mock identities. To keep the mobile and PAN screens but accept entries without verification, set `BYPASS_IDENTITY_CHECKS=1` alongside `VERIFICATION_MODE=demo`; no SMS or PAN check is made, and the flow uses the first seeded profile while still requiring bank consent. The app rejects this option in live mode. Presenter mode exposes the profile picker after bank consent.

For a phone-scanned QR demo on the same trusted network, start with `python app.py --host 0.0.0.0` and open the worker flow using the computer’s LAN address. The QR encodes the origin used to open the app. A loopback URL works on the host computer only.

## Configure live verification

The private project-root `.env` is loaded on server startup. For a fresh checkout copy `.env.example` to `.env`. Existing OS environment variables take precedence.

1. In the Twilio Console, create a Verify Service with SMS enabled. Set `TWILIO_ACCOUNT_SID` (AC…), `TWILIO_AUTH_TOKEN`, and `TWILIO_VERIFY_SERVICE_SID` (VA…). Enable SMS delivery for India in Verify Geo Permissions. Trial accounts need a verified recipient. The Verify service sends the SMS; a separate sender number is unnecessary for this implementation.
2. Set `BULKPE_API_KEY` to the server-side bearer credential enabled for PAN Premium. Use the provider dashboard to configure any account-specific IP allowlist.
3. Set `VERIFICATION_MODE=live` and restart the app. Enter your own number and the SMS code. Enter a PAN you are authorised to verify. A successful Bulkpe check advances to bank consent. The fetched statement remains a labelled demo dataset.
4. For offline fixture testing, explicitly set `VERIFICATION_MODE=demo` and restart. This enables the fixed OTP and seeded PAN registry. To accept mobile and PAN entries without checking them while preserving both screens, also set `BYPASS_IDENTITY_CHECKS=1`. Live mode never falls back to demo values or permits the bypass.

Only the returned holder name, PAN suffix, and successful provider checks are retained in the verification record. The complete Bulkpe response and SMS code are discarded. Keep the private environment file out of source control and shared archives.

Provider references: [Twilio Verify SMS](https://www.twilio.com/docs/verify/api/verification), [verification checks](https://www.twilio.com/docs/verify/api/verification-check), [Bulkpe PAN Premium](https://docs.bulkpe.in/pan-premium).

## Dashboard

The initial screen is the Gigsathi welcome page. Normally, Get started opens mobile OTP login and every fresh login continues through PAN verification, bank consent and statement fetch. With the demo-only identity bypass enabled, the mobile and PAN screens remain in the flow, entries are not verified, and bank consent is still required. Opening the mobile login page explicitly starts a fresh login for a completed session. After fetch confirmation, the workspace opens on Income breakdown, and the sidebar provides the reporting modules independently. Revoked or expired consent closes access and requires renewed consent and a new fetch. The worker and lender passports show the same five score definitions, formulas, numerical substitutions and final rounded sum.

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

