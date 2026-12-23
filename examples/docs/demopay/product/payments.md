# Payments

A **Payment** is money a customer paid into DemoPay. Key fields: `id`, `amount` (minor units),
`currency`, `status` (`pending` → `settled` / `failed`), `created_at`.

A settled payment is the only kind that can be refunded. A payment is immutable once settled; all
later money movement against it happens through Refunds.
