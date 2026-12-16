# Superseded result folders (moved here 2026-12-15)

Earlier outputs that were replaced by a later run of the same script. Kept for the record only.

| Folder | Replaced by | Difference |
|---|---|---|
| `03150202_Cahaba/fema_first/` | `results/03150202_Cahaba/2026-12-03_flood_structures_fema/fema/` (was `fema_v2/`) | Only `fema_vs_triton.csv`, identical to the one in the current folder; the current folder adds `fema_vs_triton_by_2km.csv` and `fema_masks_window.npz`. |
| `03150202_Cahaba/structures_grouped_first/` | `results/03150202_Cahaba/2026-12-03_flood_structures_fema/structures_grouped/` (was `structures_grouped_v2/`) | Duration group ordered 96hr / 24hr / 6hr; the current script orders it by extent, 96hr / 6hr / 24hr, which makes the zones nested. |
