# Reading the simulation

These equations define the educational simulator. The numbers below are worked examples, not field measurements. Distances use meters, simulated time uses seconds and velocity components use m/s.

## Distance, loss and power

For a UE and a station, `d = hypot(x_UE − x_cell, y_UE − y_cell)`. A displacement of (6, 8) gives 10 m. Height, obstacles and antenna patterns are omitted.

`PL(d) = PL₀ + 10 n log₁₀(max(d, d₀) / d₀)`. Default d₀ = 1 m, PL₀ = 40 dB and n = 3. Below 1 m the same loss applies, avoiding log₁₀(0). Each tenfold distance increase above d₀ costs 30 dB. The implementation subtracts logs for numerical range. A single exponent cannot capture shadowing or multipath.

dB expresses a power ratio. dBm expresses power relative to 1 mW. Convert dBm to mW with `10^(dBm/10)`. Convert a positive ratio to dB with `10 log₁₀(ratio)`. Adding 3 dB approximately doubles power.

`estimated RSRP = reference transmit power − PL`. With 20 dBm transmit power, 10 m gives 70 dB loss and −50 dBm received. At 100 m the result is −80 dBm. This proxy lacks actual reference-resource measurements.

## Interference and useful rate

Convert all received powers and effective noise (−100 dBm by default) to mW before summing. `γ = serving / (sum(neighbors) + noise)` and `SINR_dB = 10 log₁₀ γ`. All neighbors interfere continuously, including empty cells. Example with serving −80 dBm and two neighbors at −90 dBm each gives `10⁻⁸ / (2 × 10⁻⁹ + 10⁻¹⁰) ≈ 4.76` or 6.78 dB. Real occupancy, resource allocation and interference cancellation are absent.

`rate = 0.7 × (20 MHz / connected count) × log₂(1 + γ)` in Mbps. With four users and γ = 10 (10 dB), one device gets about 12.11 Mbps. At γ = 1 it gets 3.5 Mbps. The model assumes equal shares and continuous demand. There is no modulation cap, scheduler, retransmission or MIMO model.

## Load, delay and coverage

`u = connected / capacity` and displayed load is 100u percent. A cell with two of four slots filled shows 50%. A disabled zero-capacity cell reports zero. Occupancy does not measure physical resource block use.

`delay_ms = 5 × (1 + 2u + 1/(1+γ))` by default. At u = 0.5 and γ = 1, delay is 12.5 ms. The assumed load penalty is at most two base delays, weak signal adds up to one more. Bounds are 5–20 ms. No packets, queues or core-network delays are measured.

Network means weight each connected UE equally, using arithmetic means of displayed dBm and dB readings. This differs from averaging linear power. Missing values are excluded. Disconnected throughput is zero, unavailable readings are null and an empty network has zero coverage. Coverage counts connected UEs whose serving power reaches the configured minimum divided by all devices. With default parameters a 100 × 100 m diagonal gives approximately −84.5 dBm, above −110 dBm. Try −60 dBm to observe signal-based coverage changes. The target admission threshold is separate.

## A3-inspired mobility

Choose the strongest neighbor with a slot and RSRP ≥ −110 dBm that satisfies `target > serving + 3 dB`. Exactly 3 dB improvement fails. No absolute serving weakness is required. Hysteresis reduces oscillation. The first qualifying sample starts a per-UE timer at zero. Each subsequent qualifying sample for the same target adds the simulated step. A lost condition or changed target resets the timer. Zero TTT allows an immediate decision.

In the demo the UE starts at x = 10 and moves at 10 m/s toward x = 90, all at y = 50. At t = 4 s both distances are 40 m. At t = 5 s they are 50 and 30 m, an advantage of `30 log₁₀(50/30) ≈ 6.66 dB`. With TTT = 3 s the timer reaches 3 at tick 8. Source power is −77.09 dBm at 80 m and target power is −20 dBm at 0 m after clamping. TTT = 1 s moves the transfer to tick 6.

Transfers use a final capacity check and are instantaneous. Disconnected UEs do not reattach. Sampling can miss changes between ticks. There is no complete 3GPP A3 procedure, measurement filtering, RRC exchange or transfer failure model.
