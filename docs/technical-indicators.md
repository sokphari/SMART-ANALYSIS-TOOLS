# Technical indicators

EMA uses `alpha = 2/(period+1)` and seeds from an initial simple moving average. RSI and ATR use Wilder smoothing. RSI returns 50 for a flat sequence, 100 for positive average gain with zero average loss, and 0 for the mirrored case. ATR uses max of high-low and both previous-close gaps. Values before warm-up are null/INSUFFICIENT. ATR is volatility, not direction.

Current fixtures validate selected hand-calculated values. Trusted reference-library cross-validation, zero-range edge matrix, persisted indicator snapshots and chart subpanels remain open.
