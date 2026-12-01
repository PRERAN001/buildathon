# Income Passport component guide

## Welcome and overview

- **Demo passport** — The opening cards show one sample worker. They preview what a passport contains before you sign in.
- **Verified income and income sources** — The total adds recognised platform payouts. Each platform’s percentage is its share of that total.
- **Stability Score** — A number out of 100 describing how steady the worker’s earnings have been.
- **Loan and weekly payment preview** — The loan figure is a suggested amount to borrow. The weekly payment is the usual amount needed to repay it on the sample terms.
- **Get started and How it works** — Get started opens mobile login. How it works explains the journey from bank consent to income proof and repayment estimates.

## Mobile OTP login

- **Mobile number and +91** — Enter the ten-digit Indian mobile number you control. +91 is the country code.
- **Send or resend code** — In live mode, Twilio sends a one-time password by SMS. If you change the number, verify the code for the new number.
- **One-time password and Log in** — Enter the code from your message. A successful check confirms access to that phone and opens PAN verification.
- **Progress indicator and language** — The numbered steps show your place in onboarding. The language selector changes the login heading.

## PAN verification

- **PAN number** — Your Permanent Account Number is an Indian tax identifier with five letters, four digits, then one letter.
- **Verify PAN** — In live mode, Bulkpe checks the submitted number. A correctly formatted number still needs a successful provider result before you can continue.
- **Verified identity** — Bank consent displays the confirmed PAN holder details. The sample bank statement used later belongs to a demo profile.
- **Demo PAN registry** — In demo mode, this list supplies fictional PANs for testing the identity step.

## Bank consent

- **Bank and Account Aggregator (AA)** — The bank is the statement source. An Account Aggregator shares financial data with permission. This app simulates the statement connection.
- **Data requested and period** — These fields describe which records you are sharing and how far back the statement request goes.
- **Purpose** — The app uses the statement to identify work income and simulate a loan and repayments.
- **Validity** — The number of days the permission lasts. This is separate from the months of historical data requested.
- **Consent and fetch** — Tick the box to grant permission, then continue to the statement receipt. Revoking consent later closes lender access.
- **What we never access** — Contacts, photos, messages and unrelated phone data are outside the statement request.

## Statement fetch

- **Transactions received** — The receipt shows the period of sample bank activity available. A new worker can have a shorter history than the requested period.
- **Account holder and source** — These identify the sample worker and bank behind the fetched statement.
- **Statement fetched on** — The reference date used to select complete weeks for scoring. An incomplete current week is left out.
- **Open dashboard** — Confirms the fetch and opens income analysis. The presenter-only profile control changes which sample statement is loaded.

## Income breakdown

- **Raw credits** — All money entering the account during the scoring window, before checking where it came from.
- **Verified work income** — The sum of credits classified as recognised platform payouts. This is the starting figure for the score and loan calculation.
- **Counted and excluded** — Own-account transfers move existing money. Refunds return money, and loan disbursals are borrowed funds. Circular transfers and unrecognised credits are also excluded from work income.
- **Monthly income** — An estimate calculated as verified income divided by the number of scoring weeks, multiplied by 4.33. It represents a typical month rather than a specific calendar month.
- **Fuel, EMI and estimated take-home** — EMI means a scheduled loan instalment. Subtract detected fuel and vehicle or loan EMI debits from verified income to estimate take-home across the window. Cash expenses are invisible.
- **Weekly chart and category shares** — Each weekly point adds that week’s payouts. Platform percentages use verified income as their denominator. Credit-category percentages use all incoming credits.
- **Transaction table** — Date is when the entry occurred, counterparty is who sent or received money, narration is the bank’s description, and classification explains how the amount was treated.

## Income Passport and Stability Score

- **Consistency** — How similar weekly earnings are. The engine divides the spread of weekly totals by their average. Smaller swings earn more points. Weeks with zero earnings count.
- **Activity** — How often you earned. A week with at least one verified payout is active. The component is the fraction of active weeks multiplied by its point allowance.
- **Resilience** — How much you typically keep earning in a slow week. The engine compares the third-lowest week with the median week. A low week reaching 60% of the median earns full points.
- **Tenure** — How long the verified earning record extends. Count calendar months with work payouts. Six qualifying months earn full tenure points.
- **Trend** — Whether earnings have held up recently. Compare the median of the latest four weeks with the median of the previous eight. Matching or exceeding the earlier median earns full points.
- **Score, band and history gate** — Add the five unrounded component values, then round once. The band names the resulting stability range. A score requires at least eight active weeks and two months of history. The score measures earnings stability, not the chance of default.
- **Quality flags** — An own-account inflow is informational. Frequent round-thousand payouts are a warning. Circular money, an unusually large share in the last week, or no recognised source can put the limit on hold for review.
- **Score version** — The version identifies the set of rules and weights used for this passport. Open the worked calculation to see the inputs and points for this worker.

## Safe loan limit

- **Conservative weekly income** — The third-lowest weekly payout total. It gives the calculation a slow-week reference without relying on a single exceptionally bad week.
- **Existing weekly obligations** — Detected EMI debits spread across the scoring weeks. This estimates how much weekly income is already committed.
- **Weekly repayment cap** — Start with 15% of conservative weekly income, subtract existing weekly obligations, and floor the result at zero.
- **Loan by weekly cap and loan by income** — The first ceiling is the amount that the weekly cap could repay over the configured term at the configured rate. The second is 1.5 times estimated monthly income.
- **Band adjustment and maximum limit** — Take the lower ceiling, apply the stability band’s percentage and round down to a ₹500 increment. A high-severity flag puts the limit on hold.
- **First loan and how to qualify for more** — The first loan is the smaller of the maximum and ₹10,000. The improvement hint explains which factor matters for this profile. An increase still depends on the lender.

## Bad-week repayment preview

- **Weekly income slider** — Choose hypothetical earnings for one week to see the effect on repayment. Moving it leaves the original bank records and Stability Score unchanged.
- **Normal weekly instalment** — The baseline payment from the first loan’s schedule, assuming normal payments throughout the term.
- **Pay this week** — Usually the smaller of the baseline and 15% of the selected week’s income. A qualifying pause reduces the payment to zero.
- **Pause threshold** — A week below 40% of median earnings can use a pause. The simulation allows at most two pauses in a rolling 12-week period.
- **Deferred amount** — The gap between the baseline and what you pay this week. For example, with a ₹400 baseline and a ₹150 payment, ₹250 moves to later and accrues interest.
- **Extra weeks and manual restructure** — The preview assumes normal payments resume next week. It estimates how many extra weeks clear the deferred balance. If the permitted extension runs out, the lender needs to arrange a revised plan.
- **Single-week examples** — Each row tests one historical week independently. The rows show alternatives, rather than consecutive payments on one loan.

## Loan cost card

- **You borrow or principal** — The first loan amount before interest and the processing fee.
- **Weekly and daily figures** — The weekly figure is the scheduled payment. Dividing it by seven gives a daily equivalent for comparison. Payments are scheduled weekly.
- **Share of a slow week** — Weekly payment divided by the conservative reference week’s earnings, multiplied by 100. This shows how much of that week’s income the payment would use.
- **Annual rate and one-time fee** — The rate determines interest on unpaid principal. The processing fee is a percentage of the original loan and is added once.
- **Total repayable and extra cost** — The normal total adds all unrounded scheduled payments and the fee. Subtract the original principal to see the extra cost of borrowing.
- **Full-extension estimate** — An upper-bound illustration in which the full payment schedule is delayed by the maximum extension. A single slow week has its own estimate on the slider page.
- **Weekly payment table** — Interest is the charge on the opening balance. The principal portion reduces the debt. Remaining principal shows what is left after that payment. The fee has its own row.

## Share and QR

- **QR code and lender link** — These open the same read-only passport. A lender can scan the code or open the link directly.
- **What the lender can review** — The shared report contains income totals, score components, flags, suggested limits and weekly repayment.
- **Expiry and revoke consent** — Access ends at the displayed expiry or when consent is revoked. A saved copy of the link will then open the unavailable page.

## Lender view

- **Worker, masked PAN and bank** — These identify the statement profile being reviewed. The app uses sample bank records, and shows only the ending characters of the profile’s PAN.
- **Verified and monthly income** — The first figure covers the whole scoring window. The second converts average weekly earnings into a monthly estimate. They use the same calculations as the worker’s report.
- **Score, component breakdown and flags** — The band summarises stability. The component points explain how it was earned, and flags call attention to statement patterns that may need review.
- **Safe limit and suggested weekly repayment** — The limit is a suggested borrowing amount. The repayment is the usual weekly instalment on the first loan. The lender makes the decision.
- **Read-only access and consent date** — The lender can inspect shared calculations and weekly aggregates. The worker controls consent, and the date shows when access ends.

## Presenter profile picker

- **Demo worker** — Select a fictional worker to load that worker’s sample statement. Switching closes the previous shared passport.
- **Profile scenarios** — Rahul illustrates steady earnings, Meena seasonal earnings, Imran large swings, and Arun a short history. Vikram illustrates circular transfers and Sonal a final-week spike.
- **Scored profiles and pending review** — Scored profiles have enough history for a score. Pending review counts profiles with a high-severity flag. A worker can have a score and still have a blocked loan limit.
- **Comparison table** — Compare verified income, band, score, maximum limit and review status across the same seeded profiles.

## Unavailable passport

- **Invalid link** — The address does not identify a shared passport. Ask the worker for their current lender link.
- **Expired or revoked access** — The permission behind the link has ended. The worker needs an active consent and share link before a lender can view the report again.

## Shared controls

- **Summary cards and calculation links** — A card gives the result at a glance. Select a linked amount or a calculation link to inspect the supporting figures.
- **Search, filter and sort** — Search narrows the visible rows, a filter keeps a category, and column headings reorder the results. These controls leave the full-period totals unchanged.
- **Line, bar and ring charts** — Lines and bars show changes or compare amounts. A ring shows parts of a total. Read the legend to see which category each colour represents.
- **Voice assistant** — Open the voice button and select Start to call to ask a question. The browser may ask for microphone access. The scoring engine calculates all financial figures independently.
