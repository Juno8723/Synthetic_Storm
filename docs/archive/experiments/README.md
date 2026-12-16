# TRITON test runs before the main-stem model (2026-11)

Summaries only. Raw grids, inputs and test scripts were not kept.

## pilot_v2_review/ — test reach (Mountain Brook → Cahaba Heights)
- v1 (job 41675): dry channel, inflow from HMS 02423380 only. The upstream channel was blocked and flow reversed (`pilot_v1_RP100_all_review.png`).
- v2 (jobs 41805 spin-up, 41806 RP100_all): wall upstream, outlet slope measured along the river (0.000833), 72 h spin-up with 2.66 m³/s base flow.
  - Water balance error 0.2 %; peak delay 4 h (HMS: 2 h).
  - In deep channel cells (h > 4 m) Manning friction explained only 2–5 % of the water-surface slope; in shallow cells (h < 1 m) n = 0.035 was applied as expected.
  - Files: `v2_review_summary.txt`, `v2_review.png`, CSV tables.
- Result: the DEM channel bed is the water surface at survey time, so base flow and spin-up are not used (Choné et al., 2018).

## straight_channel_test/ — straight channel (jobs 41826, 41827)
- Q 355 m³/s, width 50 m, slope 0.000833, n 0.035, 10 m grid, 6 km long.
- Grid-aligned channel: depth 3.633 m (analytic 3.636 m), velocity 1.947 m/s (1.95), Sf/S = 0.999.
- 45° diagonal channel (stepped banks): no steady state after 6 h; depth > 20 m, velocity 0.24 m/s. Bank cells carry no flow and the flow concentrates in the centre, so stepped banks on a 10 m grid add a large loss.
- This is the most likely cause of the slow deep-channel velocity in the test reach (not quantified).
- The main-stem model uses a constant Manning n = 0.035.
