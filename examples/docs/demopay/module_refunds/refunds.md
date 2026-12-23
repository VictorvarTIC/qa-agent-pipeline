# Refunds

A **Refund** returns money against a settled Payment. Fields: `id`, `payment_id`, `amount`
(minor units), `currency`, `status`, `idempotency_key`, `created_at`.

Rules:

- A refund may be **partial** or **full**.
- The sum of all non-failed, non-rejected refunds for a payment must never exceed the payment
  amount (no over-refund). A `rejected` or `failed` refund does not count towards this sum.
- A refund's `currency` must equal the payment's currency.
- Statuses: `requested` → `approved` → `completed`, or `rejected` (never approved) or `failed`
  (approved but the payout failed).
