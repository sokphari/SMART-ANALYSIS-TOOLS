# Market structure

Confirmed highs are compared with the prior confirmed high and lows with the prior confirmed low using a tick tolerance: HH/LH/EQH and HL/LL/EQL. Latest high and low labels jointly determine direction; the implementation does not infer direction from candle color. Evidence points link to their swing IDs.

Protected high/low lifecycle, internal/external state machines, invalidation and durable structure history are not implemented yet.
