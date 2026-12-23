# Concurrent refunds

Refunds against one payment are serialized by a per-payment lock. Two refund requests that arrive
together must not **jointly** exceed the remaining refundable amount: one succeeds, the other is
rejected if it would push the total over the payment amount.

With the same `Idempotency-Key`, concurrent duplicates collapse to a single refund.
