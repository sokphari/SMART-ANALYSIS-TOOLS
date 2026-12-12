# Repainting and historical corrections

A swing is only emitted after all right bars close. Every analysis uses a bounded dataset of complete, verified-UTC candles whose interval closed by its `as_of` value. A new result never overwrites the old run; `supersedes_run_id`, dataset digest, algorithm/configuration versions and original run JSON retain an audit trail. Corrected candles have Phase 3 revision records and create a new analysis run.

Current corrections cause a full bounded replay, not affected-range recomputation. Persisted detector events do not have independent superseded statuses. Sequential candle-by-candle vs historical as-of equivalence has not yet been tested.
