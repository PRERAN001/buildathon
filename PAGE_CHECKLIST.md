# Income Passport page and figure checklist

Check figures for the **same worker, statement fetch date and scoring version**. The four verification steps precede dashboard access. The overview uses the selected worker after a completed fetch. A lender link is tied to that consent.

| Page | Data and actions to check | Reconcile with |
|---|---|---|
| Welcome / Income overview | Login form and language selection on entry; verified totals, monthly average, take-home estimate and charts after fetch | Income breakdown for the same worker |
| Mobile OTP | Send and verify the demo code. The dashboard remains locked. | Successful verification unlocks PAN |
| PAN check | Match PAN to the seeded registry. Unknown and malformed PANs show errors. | PAN-verified name on bank consent |
| Bank consent | Check bank, purpose, requested months, expiry policy and explicit consent | Fetch, share and lender consent scope |
| Fetch statement | Check profile name, fetch date and statement coverage. Arun has only five statement weeks. | Income breakdown for the same selected worker |
| Income breakdown | Raw credits, classified credits, platform sums, fuel, EMI, net estimate and monthly average | Weekly series, welcome metrics and lender income |
| Income Passport | Score, band, history gate, five component contributions and quality flags | Loan tier, presenter comparison and lender score |
| Safe loan limit | Conservative week, existing obligations, weekly cap, both ceilings, tier, rounded maximum and first loan | Loan amount on slider, cost card, share and lender page |
| Bad-week preview | Change weekly income. Check pay now, deferred amount, pauses and extra weeks. The example table treats each historical week as a separate hypothetical case. | Normal instalment on cost card and lender page. Pay plus deferred equals baseline before rounding. |
| Cost card | Check principal, term, weekly instalment, rate, fee, normal total and full-extension upper bound. Inspect each normal schedule row. | Safe first loan, slider baseline, sum of unrounded scheduled payments plus fee |
| Share / QR | Compare shared figures, open link or scan QR, then revoke consent | Same read-only lender values, link unavailable after revocation or expiry |
| Lender view | Check monthly income, weekly aggregation, score and breakdown, flags, limits, weekly instalment, consent date and lender disclaimer | Same worker’s income, passport, limit, cost and consent pages |
| Presenter profile picker | Compare all six seeded profiles; select each, reload its statement and observe the gate or fraud result | Profile-specific worker and lender pages. Switching invalidates the previous share. |

## Seeded reference values

Rahul’s 12-week scoring window has ₹74,547 in credits. The recognised payouts total ₹70,500. Subtract ₹5,302 in fuel and ₹480 in EMI for estimated take-home of ₹64,718. Monthly income is ₹70,500 ÷ 12 × 4.33 = ₹25,438.75, displayed as ₹25,439.

| Worker | Score | Maximum | First loan | Gate or high flag |
|---|---:|---:|---:|---|
| Rahul | 93 | ₹20,500 | ₹10,000 | Clear |
| Meena | 50 | ₹2,000 | ₹2,000 | Clear |
| Imran | 33 | ₹0 | ₹0 | Unstable tier factor is zero in the supplied config |
| Arun | Unavailable | Unavailable | Unavailable | Insufficient history |
| Vikram | 99 | Pending review | Pending review | Circular money |
| Sonal | 63 | Pending review | Pending review | Window dressing |

Rahul’s weekly cap is ₹857. His first loan has a displayed instalment of ₹409, a ₹200 fee, a normal total of ₹10,835 and a full-extension upper bound of ₹11,234. Displayed amounts use whole rupees. The engine sums at full precision before rounding.

## Interaction checks

- Open each enabled sidebar entry directly, refresh it, and navigate back. After fetch confirmation, reporting pages can be visited in any order.
- Follow a summary figure to its calculation or filtered source rows. Search counterparty, category or figure name. Sort dates, text and amounts in both directions.
- Narrow a table until it has no matches, then clear the controls. Filters change the table only. Dashboard totals continue to represent the full scoring window.
- Switch the weekly chart between line and bar, inspect a week, and follow a platform share to its source. Compare score contributions and loan-sizing bars with their detailed tables.
- Open the app at a phone width. Use the top-bar menu and scroll wide tables inside their own panel.
- Open a lender link independently. Only the shared summary and aggregated supporting figures are visible. Revocation or expiry closes access.

