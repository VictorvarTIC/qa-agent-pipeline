# Rounding (refunds)

Overrides the product default. A refund amount derived from a proportion (e.g. a percentage of a
multi-item payment) is rounded **down** to the currency's minor unit, never up — so rounding can
never cause the total refunded to exceed the amount paid.
