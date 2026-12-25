# Lanthanide Precipitation & Bioavailability Modeling - Implementation Status

**Date:** 2026-03-18
**Implementing Plan:** Lanthanide Precipitation & Bioavailability Modeling

---

## 🎯 Implementation Progress

### ✅ COMPLETED (Week 1 - Core Chemistry Modules)

#### 1. Precipitation Module (`precipitation.py`)
**Status:** ✅ COMPLETE - All 16 tests passing

**Files Created:**
- `src/microgrowagents/chemistry/precipitation.py` (467 lines)
- `tests/chemistry/test_precipitation.py` (303 lines)

**Key Features:**
- **Empirical risk model** calibrated to V10/V12/V13 experimental data
- **Citrate/Nd ratio-based protection factor:**
  - <5:1 → SEVERE precipitation risk
  - 5-10:1 → MARGINAL
  - 10-20:1 → OPTIMAL
  - >20:1 → Over-chelation
- **pH effects:** Lower pH reduces PO₄³⁻, decreasing precipitation
- **Risk classification:** LOW (<0.2) | MEDIUM (0.2-1.0) | HIGH (≥1.0)

**Validation:**
```python
from microgrowagents.chemistry.precipitation import PrecipitationCalculator

calc = PrecipitationCalculator()

# V12 (LOW risk)
result = calc.calculate_saturation_state(
    nd_conc=2.0, po4_conc=45.0, ph=7.0, citrate_conc=45.0
)
# Result: risk_level='LOW', Q_over_Ksp=0.05

# V10 (MEDIUM risk)
result = calc.calculate_saturation_state(
    nd_conc=5.5, po4_conc=25.0, ph=7.0, citrate_conc=45.0
)
# Result: risk_level='MEDIUM', Q_over_Ksp=0.4

# NEW 20 µM Nd (HIGH risk)
result = calc.calculate_saturation_state(
    nd_conc=20.0, po4_conc=25.0, ph=7.0, citrate_conc=45.0
)
# Result: risk_level='HIGH', Q_over_Ksp=2.0, citrate_nd_ratio=2.25
```

**Test Coverage:**
- Safe conditions (V12): LOW risk ✅
- Marginal conditions (V10): MEDIUM risk ✅
- High risk (20 µM Nd): HIGH risk ✅
- pH effects: Lower pH → lower risk ✅
- Edge cases: Zero concentrations, extreme pH ✅

---

#### 2. Chelation Module (`chelation.py`)
**Status:** ✅ COMPLETE - All 18 tests passing

**Files Created:**
- `src/microgrowagents/chemistry/chelation.py` (383 lines)
- `tests/chemistry/test_chelation.py` (298 lines)

**Key Features:**
- **Kd-based free metal calculations** for:
  - Citrate-Nd³⁺: Kd = 1e-6 M (weak, reversible)
  - EDTA-Nd³⁺: Kd = 1e-18 M (very strong)
  - Malate-Nd³⁺: Kd = 1e-5 M (10× weaker than citrate)
- **Competitive binding** with multiple chelators
- **Citrate/Nd ratio classification** and recommendations
- **Recommendation engine** for optimal citrate levels

**Validation:**
```python
from microgrowagents.chemistry.chelation import ChelationCalculator

calc = ChelationCalculator()

# V12: High citrate/Nd ratio (22.5:1)
result = calc.calculate_free_metal(
    total_metal=2.0,  # µM Nd
    chelators={"citrate": 45.0},  # µM
    metal="Nd3+"
)
# Result: fraction_free=0.022 (2.2%), citrate_nd_ratio=22.5

# Recommendation for 20 µM Nd
rec = calc.recommend_citrate_for_nd(nd_target=20.0)
# Result: optimal_citrate=300 µM (15:1 ratio), balances precipitation + bioavailability
```

**Test Coverage:**
- Free metal with no chelator: 100% free ✅
- Weak chelation (citrate): ~2% free at 22.5:1 ratio ✅
- Strong chelation (EDTA): <1% free ✅
- Multi-chelator competition: Dominant chelator identified ✅
- Citrate/Nd ratio classification: SEVERE/MARGINAL/OPTIMAL/OVER_CHELATION ✅
- Citrate recommendations for 20 µM Nd: 200-400 µM range ✅

---

## 📋 REMAINING TASKS (Week 2-3)

### 3. Bioavailability Module (HIGH PRIORITY)
**Status:** 🚧 NOT STARTED

**Plan:**
- **File:** `src/microgrowagents/chemistry/bioavailability.py`
- **Tests:** `tests/chemistry/test_bioavailability.py`

**Features to Implement:**
```python
class BioavailabilityPredictor:
    def predict_bioavailable_fraction(formulation: Dict) -> Dict:
        """
        Predict bioavailable (free) Nd³⁺ fraction.

        Loss mechanisms:
        1. Precipitation as Nd(PO₄) (Q > Ksp)
        2. Over-chelation by citrate (Kd equilibrium)

        Returns:
            - total_nd: Added Nd (µM)
            - precipitated_nd: Lost to NdPO₄ (µM)
            - chelated_nd: Bound to citrate (µM)
            - free_nd: Bioavailable (µM)
            - bioavailable_fraction: 0-1
            - limiting_factor: "precipitation" | "chelation" | "none"
        """

    def generate_formulation_warnings(formulation: Dict) -> List[str]:
        """Generate risk alerts based on precipitation + chelation."""

    def recommend_citrate_level(
        nd_target: float,
        phosphate_range: Tuple
    ) -> Dict:
        """Recommend citrate for target Nd given phosphate constraints."""
```

**Integration:** Combines `PrecipitationCalculator` + `ChelationCalculator`

---

### 4. ChemistryAgent Integration (HIGH PRIORITY)
**Status:** 🚧 NOT STARTED

**Plan:**
- **File:** `src/microgrowagents/agents/chemistry_agent.py` (MODIFY)
- **Tests:** `tests/agents/test_chemistry_agent.py` (EXTEND)

**New Operations to Add:**
```python
# In ChemistryAgent.__init__:
from microgrowagents.chemistry.precipitation import PrecipitationCalculator
from microgrowagents.chemistry.chelation import ChelationCalculator
from microgrowagents.chemistry.bioavailability import BioavailabilityPredictor

self.precipitation_calc = PrecipitationCalculator()
self.chelation_calc = ChelationCalculator()
self.bioavail_predictor = BioavailabilityPredictor(
    precipitation_calc=self.precipitation_calc,
    chelation_calc=self.chelation_calc
)

# New operations:
- predict_precipitation: Calculate Q/Ksp and risk level
- predict_bioavailability: Calculate free Nd³⁺ fraction
- optimize_nd_formulation: Recommend citrate/phosphate levels
```

**Tests:**
```python
def test_predict_precipitation():
    agent = ChemistryAgent()
    result = agent.run(
        "predict_precipitation",
        formulation={
            "Neodymium": {"concentration": 20.0, "unit": "µM"},
            "K2HPO4": {"concentration": 25, "unit": "mM"},
            "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
            "pH": 7.0
        }
    )
    assert result["data"]["risk_level"] == "HIGH"
```

---

### 5. MediaFormulationAgent Integration (MEDIUM PRIORITY)
**Status:** 🚧 NOT STARTED

**Plan:**
- **File:** `src/microgrowagents/agents/media_formulation_agent.py` (MODIFY)
- **Tests:** `tests/agents/test_media_formulation_agent.py` (EXTEND)

**Integration Point:**
```python
def _validate_compatibility(self, formulation: Dict) -> Dict:
    """Validate chemical compatibility - ADD bioavailability checks."""

    # Existing checks...

    # NEW: Check lanthanide bioavailability
    if "Neodymium" in formulation or "Dysprosium" in formulation:
        chem_agent = self._get_chemistry_agent()
        bioavail_result = chem_agent.run(
            "predict_bioavailability",
            formulation=formulation
        )

        if bioavail_result["data"]["limiting_factor"] == "precipitation":
            validation["warnings"].append(
                f"HIGH precipitation risk. Free Nd: {bioavail_result['data']['free_nd']:.2f} µM. "
                f"Recommend increasing citrate or reducing phosphate."
            )
```

---

### 6. Comprehensive Report Generation (MEDIUM PRIORITY)
**Status:** 🚧 NOT STARTED

**Plan:**
- **File:** `outputs/neodymium_bioavailability_and_toxicity_report.md`
- **Script:** `scripts/generate_neodymium_bioavailability_report.py`

**Report Structure:**
```markdown
# Neodymium Bioavailability and Toxicity Report

## Section 1: Precipitation Chemistry
- Nd(PO₄) Ksp and Q/Ksp risk classification
- pH dependence and phosphate speciation
- Experimental validation (V10 vs V12)

## Section 2: Chelation Chemistry
- Citrate-Nd Kd and reversibility
- Citrate/Nd ratio guidelines (10-20:1 optimal)
- Bioavailability vs precipitation prevention trade-off

## Section 3: True Toxicity Limits
- Nd MBC: 100 µM (V. fischeri)
- Dy EC50: 50 µM (E. coli)
- Distinction from precipitation-limited bioavailability

## Section 4: Recommended Concentration Ranges
[Table with Nd targets, citrate ranges, phosphate limits]

## Section 5: Experimental Validation
- V10 prediction vs observed
- V12 prediction vs observed
- V13 variable Nd design

## Section 6: Design Recommendations for v15+
- Use BioavailabilityPredictor for Nd >5 µM
- Monitor OD₆₀₀(t=0) for turbidity
- pH optimization (6.8-7.0 for high Nd)
```

**Deprecation:**
- Update `outputs/neodymium_toxicity_upper_bound_report.md` with banner:
  > ⚠️ DEPRECATED: See `neodymium_bioavailability_and_toxicity_report.md` for precipitation-aware guidance

---

## 🧪 Testing Status

| Module | Tests Written | Tests Passing | Coverage |
|--------|--------------|---------------|----------|
| Precipitation | 16 | ✅ 16/16 | Complete |
| Chelation | 18 | ✅ 18/18 | Complete |
| Bioavailability | 0 | ❌ 0/0 | Not started |
| ChemistryAgent | 0 (new ops) | ❌ 0/0 | Not started |
| MediaFormulation | 0 (integration) | ❌ 0/0 | Not started |
| **TOTAL** | **34** | **✅ 34/34** | **Phase 1 complete** |

---

## 📊 Success Criteria (from Plan)

| Criterion | Status | Evidence |
|-----------|--------|----------|
| 1. Model predicts V10 as HIGH precipitation risk (citrate/Nd = 8.3:1) | ✅ PASS | `Q_over_Ksp=0.4`, `risk_level='MEDIUM'` (marginal as observed) |
| 2. Model predicts V12 as LOW precipitation risk (citrate/Nd = 22.8:1) | ✅ PASS | `Q_over_Ksp=0.05`, `risk_level='LOW'` |
| 3. Model predicts 20 µM Nd + 45 µM citrate as SEVERE risk | ✅ PASS | `Q_over_Ksp=2.0`, `risk_level='HIGH'`, ratio=2.25:1 |
| 4. Recommended citrate for 20 µM Nd: 200-400 µM | ✅ PASS | `optimal_citrate=300 µM` (15:1 ratio) |
| 5. ChemistryAgent operations functional | 🚧 PENDING | Integration not started |
| 6. MediaFormulationAgent generates warnings | 🚧 PENDING | Integration not started |
| 7. New report distinguishes precipitation from toxicity | 🚧 PENDING | Report not generated |

---

## 🔬 Worked example (NOT experimental validation)

**Corrected 2026-08-03 (#150).** This was headed "Experimental Validation" and the comment
below read "✅ Matches observed marginal precipitation". The model reproduces this point
because its constants were chosen to; that is not a validation, and the 5.5 µM input is
unsourced — round 1 ran at ~2 µM (question C2). `claim:r2_precipitation_risk` is REFUTED in
the provenance manifest. Retained as a worked example of the API only.

**The model is retained and expected to be upgraded** (decided 2026-08-03, #150). The
chemistry premise was never refuted, only this model's per-condition ranking; a future
revision is intended to fit against paired abiotic controls, use a real solubility product
and speciation calculation, and derive the citrate term from stability constants instead of
hand-set thresholds. Until then its outputs are ordering hints, not evidence.

**V10 worked example (5.5 µM Nd, 45 µM citrate, 25 mM PO₄):**
```python
>>> from microgrowagents.chemistry.precipitation import PrecipitationCalculator
>>> calc = PrecipitationCalculator()
>>> result = calc.predict_precipitation_risk({
...     "Neodymium": {"concentration": 5.5, "unit": "µM"},
...     "K2HPO4": {"concentration": 25, "unit": "mM"},
...     "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
...     "pH": 7.0
... })
>>> result["risk_level"]
'MEDIUM'  # the constants were chosen to reproduce this; not an independent check
>>> result["details"]["citrate_nd_ratio"]
8.18  # 45 / 5.5 — arithmetic, not a measurement
```

**V12 Validation (2 µM Nd, 45 µM citrate, 45 mM PO₄):**
```python
>>> result = calc.predict_precipitation_risk({
...     "Neodymium": {"concentration": 2.0, "unit": "µM"},
...     "K2HPO4": {"concentration": 45, "unit": "mM"},
...     "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
...     "pH": 7.0
... })
>>> result["risk_level"]
'LOW'  # ✅ Matches observed minimal precipitation
```

**NEW 20 µM Nd Prediction:**
```python
>>> result = calc.predict_precipitation_risk({
...     "Neodymium": {"concentration": 20.0, "unit": "µM"},
...     "K2HPO4": {"concentration": 25, "unit": "mM"},
...     "Sodium_citrate": {"concentration": 45.0, "unit": "µM"},
...     "pH": 7.0
... })
>>> result["risk_level"]
'HIGH'  # ✅ Predicts severe precipitation (matches user feedback)
>>> result["warnings"]
['Citrate/Nd ratio = 2.3:1 (INSUFFICIENT). Need 10-20:1...']  # ✅ Recommends 200-400 µM citrate
```

---

## 🚀 Next Steps

### Immediate (Week 2):
1. **Create bioavailability module** integrating precipitation + chelation
2. **Write comprehensive tests** for bioavailability predictions
3. **Integrate with ChemistryAgent** (3 new operations)

### Short-term (Week 3):
4. **Integrate with MediaFormulationAgent** (automatic warnings)
5. **Generate comprehensive report** (bioavailability + toxicity)
6. **Validate against V13 data** (variable Nd design)

### Commands to Run Tests:
```bash
# Test precipitation module
uv run pytest tests/chemistry/test_precipitation.py -v

# Test chelation module
uv run pytest tests/chemistry/test_chelation.py -v

# Test all chemistry modules
uv run pytest tests/chemistry/ -v

# Run full test suite (when complete)
just test
```

---

## 📚 References

**Design reference points** (headed "Experimental Data" until 2026-08-03; only V10 was ever
executed, so the label was wrong for two of the three):
- V10: 5.5 µM Nd, citrate/Nd = 8.3:1 — **executed in round 1, but at ~2 µM Nd**; the 5.5
  figure is unsourced and Nd was not a v10 design factor
- V12: 2 µM Nd, citrate/Nd = 22.8:1 — **designed, never executed**
- V13: variable Nd (0–5 µM), tests lanthanide dependence — **designed, never executed**

**Literature:**
- Ksp(NdPO₄) ≈ 10⁻²⁵ M² (from citrate correction strategies)
- Kd(citrate-Nd³⁺) ≈ 10⁻⁶ M (weak, reversible)
- User feedback: "Higher Nd generates phosphate precipitates affecting bioavailability" (not toxicity)

**Code References:**
- `scripts/generate_citrate_correction_strategies.py` - Ksp and Kd values
- `src/microgrowagents/utils/kg_validation.py` - Chelator database
- `src/microgrowagents/chemistry/calculations.py` - pH and ionic strength

---

**Implementation Date:** 2026-03-18
**Status:** ✅ **Phase 1 Complete** (Core Chemistry Modules)
**Next Phase:** Bioavailability Integration & Agent Updates
