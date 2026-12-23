# Extend the refund window from 90 to 180 days

## Context

Customers increasingly request refunds between three and six months after paying. The current
refund window of 90 days rejects those requests. We want to extend the window to 180 days.

## Change

- `refund_window_days` becomes **180** (was 90).
- A refund requested within 180 days of the payment is accepted; after 180 days it is rejected
  with `422 refund_window_closed`, as today.
- The boundary stays inclusive: exactly 180 days after the payment is still allowed.

## Acceptance criteria

1. A refund requested 120 days after the payment, previously rejected, is now accepted.
2. A refund requested exactly 180 days after the payment is accepted.
3. A refund requested 181 days after the payment is rejected with `refund_window_closed`.
4. No change to over-refund, currency, or idempotency rules.

## Out of scope

Changing how the window is measured (still from the payment date), and any UI copy.
