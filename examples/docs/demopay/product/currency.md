# Currency and amounts

All amounts are integers in the currency's **minor units** (e.g. cents). A request expressed with
more precision than the currency allows is rejected with `422`.

Every money operation carries a `currency`. An operation whose `currency` differs from the parent
record's currency is rejected — DemoPay never converts currencies implicitly.
