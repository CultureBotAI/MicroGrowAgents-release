# Decision record: ART run `dbtl3_590` (590 nm)

Decisions behind the ART run on *Methylobacterium extorquens* AM1 DBTL1 growth data at 590 nm.
All decisions made by Saad Naseem on 2026-11-22, before the run started. The run went from
2026-11-23 06:57 to 10:43 UTC (`results/dbtl3_590/state.json`).

## Training data

- **Source:** the DBTL1 plate reads (four plates, SN1_1c to SN1_4c), 590 nm, 48 h.
- **Response:** `AUC_590`, the area under the net OD590 curve over 48 h. Net OD is each well's
  OD590 minus its own reading at time 0. Objective: maximize.
- **Inputs:** six medium components in mM (Phosphates, NH4SO4, CoCl2, Succinate, Methanol, PQQ),
  searched within the bounds in `input/bounds.csv`.
- **Rows:** one row per well, replicates not averaged. 288 wells from 69 designs (68 MPOB designs
  plus `ctrl_media`, which has 16 wells). Line names are `<design>-r<k>`; ART groups rows by design.
- **Built by:** `scripts/01_build_training_table.py` → `training/art_training_590.csv`.

## Decisions on the data

1. **MPOB_001 left out (all 4 wells).** Its replicate coefficient of variation is 40 %. The four
   growth curves separate after about 12 h: two keep growing and two decline. Their mean describes
   none of them, and no single well is an outlier that could be removed on its own. The four wells
   are listed in `training/excluded_wells.csv`.
2. **All other replicates kept.** That includes 12 wells whose AUC is more than 15 % from their
   design's median. Their curves have normal shape, so they were treated as real well-to-well
   variation. The 740 nm run also kept all replicates.
3. **No plate correction.** AUC is used as measured. The `ctrl_media` wells on plate SN1_3c read
   lower than on the other plates (mean AUC 3.50 vs 3.90 to 4.14). Correcting only this run would
   have made it no longer comparable with the 740 nm run on the same plates. The known consequence:
   designs on plate SN1_3c may be about 10 % low.

## ART parameters

Every setting matches the 740 nm DBTL3 run, so the two runs differ only in the response
(wavelength) and in the MPOB_001 exclusion. All values are inside the ranges used in published
ART work, except the number of TPOT models (8, ART's maximum; published runs used 1 to 4).

| Setting | Value |
|---|---|
| Level-0 models | 7 scikit-learn + 8 TPOT (`num_sklearn_models`, `num_tpot_models`) |
| Cross-validation | 10 partitions, grouped by design (`cross_val_partitions`) |
| Random seed | 10 |
| Cores / parallel-tempering chains | 10 (`max_mcmc_cores`) |
| Search depth | 100,000 iterations (`niter`) |
| Recommendations | 70: 35 exploitation (alpha 0) + 35 exploration (alpha 0.9) |
| Minimum distance between designs | 1.0 requested (`rel_rec_distance`); ART relaxed it to 0.8 in both batches because too few candidates met 1.0 |
| Search bounds | `input/bounds.csv` |

The full configuration is `results/dbtl3_590/config_used.json`.

## Sources

- Radivojević T. et al. (2020) A machine learning Automated Recommendation Tool for synthetic
  biology. *Nat Commun* 11:4879. doi:10.1038/s41467-020-18008-4
- Zournas A. et al. (2025) *Commun Biol* 8:630. doi:10.1038/s42003-025-08039-2 (ART media
  optimization; source of the published parameter ranges)
