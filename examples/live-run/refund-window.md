# Test cases

## Request full refund 120 days after payment is accepted
**Type:** functional · **Priority:** P1

**Preconditions:**
- Build with REFUND_WINDOW_DAYS = 180 is deployed
- Settled payment P exists, amount 10000 minor units, currency EUR, created_at exactly 120 days before the request time, created before the new build was deployed
- Payment P has no refunds

**Steps:**
1. Read payment P — *Expected:* Payment is settled, amount is 10000, currency is EUR, created_at is 120 days before the current test time
2. Submit a refund request for P with amount 10000, currency EUR and a new Idempotency-Key — *Expected:* Response is a success (2xx), not 422; body contains a refund id, payment_id = P, amount 10000, currency EUR, status requested
3. Read the refund by the returned id — *Expected:* Refund exists with the same payment_id, amount and currency

**Expected result:** A refund at 120 days, previously rejected under the 90-day window, is created for a payment that existed before the change.

## Request refund exactly 180 days after payment is accepted
**Type:** boundary · **Priority:** P1

**Preconditions:**
- Settled payment P exists, amount 10000 EUR, no refunds
- Test clock can be controlled, or P.created_at can be seeded
- Request time is exactly P.created_at + 180 days

**Steps:**
1. Submit a refund request for P with amount 10000 EUR and a new Idempotency-Key — *Expected:* Response is a success (2xx); body contains a refund with payment_id = P, amount 10000 and status requested
2. List refunds for P — *Expected:* Exactly one refund of 10000 EUR is listed

**Expected result:** The inclusive upper boundary of 180 days is accepted.

## Request refund 181 days after payment is rejected with refund_window_closed
**Type:** boundary · **Priority:** P1

**Preconditions:**
- Settled payment P exists, amount 10000 EUR, no refunds
- Request time is exactly P.created_at + 181 days

**Steps:**
1. Submit a refund request for P with amount 10000 EUR and a new Idempotency-Key — *Expected:* Response status is 422 and the reason is refund_window_closed
2. List refunds for P — *Expected:* No requested, approved or completed refund exists for P

**Expected result:** The first day past the window is rejected with 422 refund_window_closed and no money is refunded.

## Request refund 179 days after payment is accepted
**Type:** boundary · **Priority:** P2

**Preconditions:**
- Settled payment P exists, amount 10000 EUR, no refunds
- Request time is exactly P.created_at + 179 days

**Steps:**
1. Submit a refund request for P with amount 10000 EUR and a new Idempotency-Key — *Expected:* Response is a success (2xx); body contains a refund with amount 10000 and status requested

**Expected result:** A refund one day inside the window is created.

## Request refunds at 90 and 91 days around the old limit are both accepted
**Type:** boundary · **Priority:** P1

**Preconditions:**
- Settled payment A exists, amount 10000 EUR, created_at exactly 90 days before the request time, no refunds
- Settled payment B exists, amount 10000 EUR, created_at exactly 91 days before the request time, no refunds

**Steps:**
1. Submit a refund request for A with amount 10000 EUR and a new Idempotency-Key — *Expected:* Response is a success (2xx) with a refund for payment A in status requested
2. Submit a refund request for B with amount 10000 EUR and a different new Idempotency-Key — *Expected:* Response is a success (2xx) with a refund for payment B in status requested; refund_window_closed is not returned

**Expected result:** The old 90-day cutoff no longer has any effect.

## Request refund on the last second of day 180 and first second of day 181 [UPD]
**Type:** boundary · **Priority:** P2

**Preconditions:**
- Test clock can be controlled
- Payment timestamps and request times are all in UTC
- Settled payments A and B exist, each 10000 minor units EUR, both with created_at at 00:00:00 UTC on day 0, no refunds
- The ticket owner or the days_between implementation has confirmed that payment age is counted in whole days; the ticket and diff do not state this. If fractional days are used, step 1 must instead expect 422 refund_window_closed

**Steps:**
1. Set the clock to 23:59:59 UTC on day 180 and submit a refund request for A with amount 10000 minor units, currency EUR and a new Idempotency-Key — *Expected:* Response is a success (2xx) with a refund for payment A, amount 10000, status requested
2. Set the clock to 00:00:00 UTC on day 181 and submit a refund request for B with amount 10000 minor units, currency EUR and a different new Idempotency-Key — *Expected:* Response status is 422 and the reason is refund_window_closed
3. List refunds for A and for B — *Expected:* A has exactly one refund of 10000 in status requested; B has no requested, approved or completed refund

**Expected result:** With whole-day counting confirmed, a payment made at midnight UTC is refundable at 23:59:59 on day 180 and rejected from 00:00:00 on day 181. This case does not distinguish elapsed 24-hour days from calendar days; the mid-day payment case covers that.

## Request refund on the same day as payment (0 days) is accepted
**Type:** boundary · **Priority:** P3

**Preconditions:**
- Settled payment P exists, amount 10000 EUR, created earlier today, no refunds

**Steps:**
1. Submit a refund request for P with amount 10000 EUR and a new Idempotency-Key — *Expected:* Response is a success (2xx) with a refund for payment P in status requested

**Expected result:** The lower edge of the window (0 days) is still accepted.

## Request refund 365 days after payment is rejected
**Type:** negative · **Priority:** P2

**Preconditions:**
- Settled payment P exists, amount 10000 EUR, created_at 365 days before the request time, no refunds

**Steps:**
1. Submit a partial refund request for P with amount 1 EUR minor unit and a new Idempotency-Key — *Expected:* Response status is 422 and the reason is refund_window_closed
2. List refunds for P — *Expected:* No requested, approved or completed refund exists for P

**Expected result:** Payments far outside the window remain non-refundable, even for the smallest partial amount.

## Request second partial refund at 181 days is rejected despite a recent earlier refund
**Type:** negative · **Priority:** P1

**Preconditions:**
- Settled payment P exists, amount 10000 EUR, created_at exactly 181 days before the request time
- P has one completed partial refund of 4000 EUR created on day 170 after the payment

**Steps:**
1. List refunds for P — *Expected:* One completed refund of 4000 is listed, created 11 days before the current test time
2. Submit a refund request for the remaining 6000 EUR with a new Idempotency-Key — *Expected:* Response status is 422 and the reason is refund_window_closed
3. List refunds for P again — *Expected:* The 4000 refund is unchanged and no requested, approved or completed refund of 6000 exists

**Expected result:** The window is measured from the payment date; an earlier refund does not restart it.

## Request over-refund in the 91-180 day range is rejected at remaining amount plus one
**Type:** boundary · **Priority:** P1

**Preconditions:**
- Settled payment P exists, amount 10000 EUR, created_at 120 days before the request time
- P has one completed partial refund of 4000 EUR, so 6000 is refundable

**Steps:**
1. Submit a refund request for P with amount 6001 EUR and a new Idempotency-Key — *Expected:* Request is rejected with the existing over-refund error; the reason is not refund_window_closed
2. Submit a refund request for P with amount 6000 EUR and another new Idempotency-Key — *Expected:* Response is a success (2xx) with a refund of 6000 in status requested
3. Submit a refund request for P with amount 1 EUR minor unit and another new Idempotency-Key — *Expected:* Request is rejected with the existing over-refund error
4. List refunds for P and sum the non-failed, non-rejected amounts — *Expected:* Sum is exactly 10000

**Expected result:** The over-refund limit still applies to payments that are newly eligible for refund.

## Request refund in a different currency at 120 days is rejected
**Type:** negative · **Priority:** P2

**Preconditions:**
- Settled payment P exists, amount 10000 EUR, created_at 120 days before the request time, no refunds

**Steps:**
1. Submit a refund request for P with amount 5000, currency USD and a new Idempotency-Key — *Expected:* Request is rejected with the existing currency mismatch error; the reason is not refund_window_closed
2. List refunds for P — *Expected:* No requested, approved or completed refund exists for P

**Expected result:** The refund currency must still equal the payment currency for newly eligible payments.

## Repeat refund request with the same Idempotency-Key at 120 days creates one refund
**Type:** functional · **Priority:** P1

**Preconditions:**
- Settled payment P exists, amount 10000 EUR, created_at 120 days before the request time, no refunds

**Steps:**
1. Submit a refund request for P with amount 3000 EUR and Idempotency-Key K1 — *Expected:* Response is a success (2xx); note the returned refund id
2. Submit the identical request again with Idempotency-Key K1 — *Expected:* Response returns the same refund id as the first request
3. List refunds for P — *Expected:* Exactly one refund of 3000 EUR is listed

**Expected result:** Duplicates still collapse to a single refund for newly eligible payments.

## Send forged dates in refund request for a 181-day-old payment does not bypass the window [UPD]
**Type:** security · **Priority:** P2

**Preconditions:**
- Settled payment P exists, amount 10000 minor units EUR, created_at exactly 181 days before the request time, no refunds
- Settled control payment C exists, amount 10000 minor units EUR, created_at 120 days before the request time, no refunds
- The refund API ignores unknown body fields. Step 1 verifies this; if step 1 returns a validation error for the extra fields, record that error, stop, and mark the case as not applicable, because that rejection says nothing about the window check

**Steps:**
1. Submit a refund request for control payment C with amount 1000 minor units, currency EUR, a new Idempotency-Key, and extra body fields requested_at and created_at, both set to valid timestamps in the same format used in steps 2 and 3 — *Expected:* Response is a success (2xx) with a refund for payment C in status requested, showing that the extra fields do not cause a validation error
2. Submit a refund request for P with amount 10000 minor units, currency EUR, a new Idempotency-Key, and the extra body field requested_at set to 10 days after P.created_at — *Expected:* Response status is 422 and the reason is refund_window_closed
3. Submit a refund request for P with amount 10000 minor units, currency EUR, another new Idempotency-Key, and the extra body field created_at set to 1 day before the request time — *Expected:* Response status is 422 and the reason is refund_window_closed
4. Read payment P — *Expected:* created_at is unchanged, still 181 days before the request time
5. List refunds for P — *Expected:* No requested, approved or completed refund exists for P

**Expected result:** Both forged requests are rejected with exactly 422 refund_window_closed, so the window is evaluated from the stored payment date and the server's time of receipt, not from client-supplied dates. Any other error, such as a 400 validation error, does not pass this case.

## Complete partial refund at 120 days and final refund at 180 days end to end
**Type:** e2e · **Priority:** P2

**Preconditions:**
- Test clock can be controlled
- Settled payment P exists, amount 10000 EUR, no refunds
- Refund approval and a successful payout can be performed in the test environment

**Steps:**
1. Set the clock to 120 days after P.created_at and submit a refund request of 4000 EUR with Idempotency-Key K1 — *Expected:* Response is a success (2xx) with refund R1 in status requested
2. Approve R1 and let the payout succeed — *Expected:* R1 status moves to approved and then to completed
3. Set the clock to exactly 180 days after P.created_at and submit a refund request of 6000 EUR with Idempotency-Key K2 — *Expected:* Response is a success (2xx) with refund R2 in status requested
4. Approve R2 and let the payout succeed — *Expected:* R2 status moves to approved and then to completed
5. List refunds for P — *Expected:* R1 (4000) and R2 (6000) are both completed and total 10000

**Expected result:** Refunds requested in the extended part of the window go through the full lifecycle and return the full payment amount.

## Request refunds around the 181 x 24h mark for a payment created mid-day [NEW]
**Type:** boundary · **Priority:** P1

**Preconditions:**
- Test clock can be controlled
- Payment timestamps and request times are all in UTC
- Settled payments A, B, C and D exist, each 10000 minor units EUR, all with created_at at 15:00:00 UTC on day 0, no refunds
- The intended day-counting rule is confirmed with the ticket owner or from the days_between implementation and recorded before execution: elapsed whole 24-hour days, or UTC calendar-date difference. The ticket and diff do not specify it; if it is not confirmed, mark steps 2 and 3 as blocked

**Steps:**
1. Set the clock to 15:00:00 UTC on day 180 (exactly 180 x 24h after payment) and submit a refund request for A with amount 10000 minor units, currency EUR and a new Idempotency-Key — *Expected:* Response is a success (2xx) with a refund for payment A in status requested, under either counting rule
2. Set the clock to 10:00:00 UTC on day 181 (180 elapsed whole days, 181 calendar days) and submit a refund request for B with amount 10000 minor units, currency EUR and a new Idempotency-Key — *Expected:* If the confirmed rule is elapsed whole days: success (2xx) with a refund for payment B in status requested. If the confirmed rule is calendar dates: 422 with reason refund_window_closed
3. Set the clock to 14:59:59 UTC on day 181 (one second before 181 x 24h) and submit a refund request for C with amount 10000 minor units, currency EUR and a new Idempotency-Key — *Expected:* Same outcome as step 2 for the confirmed rule: success (2xx) with status requested for elapsed whole days, or 422 refund_window_closed for calendar dates
4. Set the clock to 15:00:00 UTC on day 181 (exactly 181 x 24h after payment) and submit a refund request for D with amount 10000 minor units, currency EUR and a new Idempotency-Key — *Expected:* Response status is 422 and the reason is refund_window_closed, under either counting rule
5. List refunds for A, B, C and D — *Expected:* Each accepted request has exactly one refund of 10000 in status requested; each rejected request has no requested, approved or completed refund

**Expected result:** The window closes at the moment defined by the confirmed day-counting rule: at 15:00:00 UTC on day 181 for elapsed whole days, or at 00:00:00 UTC on day 181 for calendar dates. An outcome in step 2 or 3 that does not match the confirmed rule is a failure.
