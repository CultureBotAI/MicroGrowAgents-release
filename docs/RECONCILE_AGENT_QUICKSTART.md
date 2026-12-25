# ReconcileAgent Quick Start Guide

## 🚀 Getting Started (60 seconds)

### 1. Run Your First Reconciliation

```bash
cd ~/Documents/VIMSS/ontology/KG-Hub/KG-Microbe/MicroGrowAgents/MicroGrowAgents

uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id v10_maxprooptblock_long__results \
    --organism SAMN31331780 \
    --analysis condition
```

**Expected output:**
```
✅ Reconciliation Complete!
📊 Discrepancies found: 81
Agreement scores:
  • FBA: 60.87%
  • Genome: 60.87%
  • GapMind: 60.87%

📁 Results saved to: outputs/reconciliation/
```

### 2. View Results

```bash
# View discrepancies
head -20 outputs/reconciliation/v10_maxprooptblock_long__results_condition_discrepancies.tsv

# Open in Excel/Numbers
open outputs/reconciliation/v10_maxprooptblock_long__results_condition_discrepancies.tsv
```

### 3. Analyze Specific Aspects

```bash
# Organism requirements only (fast)
uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id v10_maxprooptblock_long__results \
    --organism SAMN31331780 \
    --analysis organism

# Comprehensive (all analyses)
uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id v10_maxprooptblock_long__results \
    --organism SAMN31331780 \
    --analysis comprehensive
```

## 📊 Understanding Output Files

### Condition Discrepancies TSV

**Location:** `outputs/reconciliation/{source_data_id}_condition_discrepancies.tsv`

**Key Columns:**
- `condition_id`: MPOB_001 to MPOB_069
- `experimental_od`: Measured OD600 (normalized)
- `data_source`: FBA / Genome / GapMind
- `predicted_growth`: True/False prediction
- `observed_growth`: True/False actual result
- `discrepancy_type`: Classification of mismatch
- `severity`: high / medium / low
- `rationale`: Why the discrepancy occurred
- `solution`: Recommended action

**Example Row:**
```tsv
MPOB_015  0.513  FBA  False  True  predicted_no_growth_observed_growth  high  FBA predicted auxotrophy...  Search for alternative genes...
```

## 🎯 Common Use Cases

### Use Case 1: Debug FBA Model Accuracy

**Goal:** Identify conditions where FBA predictions are wrong

```bash
uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id v10_maxprooptblock_long__results \
    --organism SAMN31331780 \
    --analysis condition

# Then filter results for FBA discrepancies
awk -F'\t' '$3 == "FBA"' outputs/reconciliation/v10_maxprooptblock_long__results_condition_discrepancies.tsv
```

### Use Case 2: Validate Auxotrophy Predictions

**Goal:** Confirm which nutrients are truly essential

```bash
uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id v10_maxprooptblock_long__results \
    --organism SAMN31331780 \
    --analysis organism
```

Check output for:
- `confirmed_auxotrophies`: Predictions validated by experiments
- `refuted_auxotrophies`: Predictions contradicted by experiments

### Use Case 3: Compare Prediction Methods

**Goal:** Which data source is most reliable?

```bash
uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id v10_maxprooptblock_long__results \
    --organism SAMN31331780 \
    --analysis comprehensive
```

Look for `reliability_scores` in output:
- **High (≥0.8):** Trustworthy predictor
- **Medium (0.5-0.8):** Use with caution
- **Low (<0.5):** Needs improvement

## 🐍 Python API

### Quick Example

```python
from microgrowagents.skills.simple.reconcile_growth_predictions import (
    reconcile_growth_predictions
)

# Run reconciliation
result = reconcile_growth_predictions(
    experimental_data_path="outputs/experimental_analysis",
    source_data_id="v10_maxprooptblock_long__results",
    organism="SAMN31331780",
    analysis_type="condition"
)

# Check results
if result["success"]:
    print(f"Found {result['discrepancy_count']} discrepancies")
    print(f"FBA agreement: {result['agreement_scores']['FBA']['agreement_rate']:.2%}")
else:
    print(f"Error: {result['error']}")
```

### Advanced Example

```python
from microgrowagents.agents.reconcile_agent import ReconcileAgent

# Initialize agent
agent = ReconcileAgent()

# Run comprehensive analysis
result = agent.run(
    query="comprehensive reconciliation",
    experimental_data_path="outputs/experimental_analysis/v10_results.tsv",
    organism="SAMN31331780",
    output_dir="outputs/reconciliation"
)

# Access detailed results
condition_analysis = result["condition_analysis"]
organism_analysis = result["organism_analysis"]
reliability = result["reliability_scores"]

# Iterate through discrepancies
for disc in condition_analysis["discrepancies"]:
    if disc["severity"] == "high":
        print(f"⚠️  {disc['condition_id']}: {disc['rationale']}")
```

## 🔧 Troubleshooting

### Issue: "File not found"

**Problem:** Can't find experimental data file

**Solution:** Check file path and source_data_id
```bash
# List available files
ls outputs/experimental_analysis/*_replicate_statistics.tsv

# Use correct source_data_id
uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id <correct_id> \
    --organism SAMN31331780 \
    --analysis condition
```

### Issue: "No discrepancies found"

**Problem:** All predictions match experimental results

**Solution:** This is good! Check agreement scores:
```bash
# Should show high agreement rates (>0.8)
grep "Agreement scores" outputs/reconciliation/*.txt
```

### Issue: "Too many discrepancies"

**Problem:** Most predictions are wrong

**Causes:**
1. Wrong organism ID
2. Contaminated experimental data
3. Prediction models need calibration

**Solutions:**
```bash
# Verify organism ID
uv run python -c "from microgrowagents.agents.genome_function_agent import GenomeFunctionAgent; agent = GenomeFunctionAgent(); print(agent.list_organisms())"

# Check experimental data quality
head outputs/experimental_analysis/v10_maxprooptblock_long__results_replicate_statistics.tsv
```

## 📚 Learn More

- **Full Documentation:** [docs/reconcile_agent.md](reconcile_agent.md)
- **Implementation Details:** [docs/RECONCILE_AGENT_IMPLEMENTATION.md](RECONCILE_AGENT_IMPLEMENTATION.md)
- **Test Examples:** `tests/test_reconcile_agent.py`

## 🆘 Getting Help

1. Check documentation: `docs/reconcile_agent.md`
2. Run tests: `uv run pytest tests/test_reconcile*.py -v`
3. View examples: `tests/test_reconcile_agent.py`
4. GitHub issues: [MicroGrowAgents Issues](https://github.com/CultureBotAI/MicroGrowAgents/issues)

## ⚡ Performance Tips

### Tip 1: Skip Literature Search (Faster)

```bash
# Add --no-literature for 3x speedup
uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id v10_maxprooptblock_long__results \
    --organism SAMN31331780 \
    --analysis comprehensive \
    --no-literature
```

### Tip 2: Adjust Growth Threshold

```bash
# Lower threshold = more conditions classified as "growth"
uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id v10_maxprooptblock_long__results \
    --organism SAMN31331780 \
    --analysis condition \
    --growth-threshold 0.05
```

### Tip 3: Run Multiple Analyses in Parallel

```bash
# Condition-level
uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id v10_maxprooptblock_long__results \
    --organism SAMN31331780 \
    --analysis condition \
    --output-dir outputs/reconciliation/condition &

# Organism-level
uv run python scripts/reconcile_growth_predictions.py \
    --data outputs/experimental_analysis \
    --source-data-id v10_maxprooptblock_long__results \
    --organism SAMN31331780 \
    --analysis organism \
    --output-dir outputs/reconciliation/organism &

wait
```

## 🎓 Next Steps

After running your first reconciliation:

1. **Analyze Top Discrepancies**
   - Sort TSV by severity
   - Focus on high-severity issues first
   - Test proposed solutions

2. **Validate Predictions**
   - Design follow-up experiments
   - Test alternative pathways
   - Refine models

3. **Improve Predictions**
   - Update FBA constraints based on rationales
   - Add missing genes to genome annotations
   - Calibrate GapMind thresholds

4. **Iterate**
   - Re-run reconciliation after improvements
   - Track agreement score improvements over time
   - Document successful solutions
