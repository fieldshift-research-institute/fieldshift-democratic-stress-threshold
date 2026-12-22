# Path to a later read-only integration

Nothing here is built, approved or requested. Every step needs its own owner decision.

1. Legal and ethical review of purpose, data and responsibility.
2. Data agreement; aggregated, minimised weekly values; no vulnerability details, no personal data.
3. Read-only adapter with a scoped, short-lived credential held on a server, never in the browser or this public repository.
4. Separate staging environment; tested backup and restore; monitoring of the adapter itself.
5. Silent period: suggestions are logged and compared with people's decisions. Entry and stop criteria are fixed beforehand.
6. Any action that affects operations needs a decision by a named person each time, with rollback tested first.

The flags `ACR_EMPIRICAL_DATA`, `ACR_LIVE_ACTIONS` and `ACR_DATA_COLLECTION` stop the build when set to true, so none of these steps can
be taken by a configuration change alone.
