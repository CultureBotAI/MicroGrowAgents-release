"""
Skill: FBA Gene Deletion for Lanthanophore Flux

Uses COBRApy single-gene deletion analysis to identify which gene knockouts
redirect carbon flux toward lanthanophore (methylolanthanin) biosynthesis in
Methylorubrum extorquens AM1.

Scientific context:
- Methylolanthanin is a peptidic hydroxamate-type lanthanophore secreted by
  M. extorquens AM1 under low-iron conditions.
- It chelates and mobilises lanthanide ions (La, Ce, Nd) for XoxF-MDH.
- Goal: identify gene deletions that increase flux through the siderophore /
  hydroxamate biosynthesis branch without abolishing growth.
- Methylolanthanin is not in standard metabolic databases, so we use a proxy
  "lanthanophore demand" reaction assembled from known biosynthesis precursors
  (glycine, serine, acetyl-CoA via IucA/IucC-type hydroxamate synthases).

Approach:
1. Load SBML model and apply MP medium constraints.
2. Add a proxy lanthanophore demand reaction if no siderophore reaction exists.
3. Run COBRApy single_gene_deletion across all model genes.
4. Score each deletion by: retained growth fraction AND lanthanophore proxy flux.
5. Return ranked candidates with predicted flux changes and growth impact.

Author: MicroGrowAgents Team
Date: 2026-04-14
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from microgrowagents.skills.base_skill import BaseSkill, SkillMetadata, SkillParameter


# Proxy reaction stoichiometry for the lanthanophore demand reaction.
# Represents the hydroxamate condensation step in methylolanthanin biosynthesis:
#   glycine + serine + acetyl-CoA + ATP → methylolanthanin_proxy + CoA + AMP + PPi
# All metabolite IDs use BIGG/ModelSEED naming conventions common in CarveMe models.
PROXY_RXNS: Dict[str, Dict[str, float]] = {
    "LANTHANOPHORE_DEMAND": {
        # Substrates (negative stoichiometry)
        "gly__L_c": -1.0,    # L-glycine (hydroxamate backbone)
        "ser__L_c": -1.0,    # L-serine (peptide chain)
        "accoa_c": -1.0,     # Acetyl-CoA (N-hydroxylation substrate)
        "atp_c": -1.0,       # ATP (activation)
        # Products (positive stoichiometry)
        "coa_c": 1.0,        # CoA released
        "amp_c": 1.0,        # AMP released
        "ppi_c": 1.0,        # Pyrophosphate released
        # methylolanthanin_proxy is excreted (exchange added separately)
    },
}

# Minimum fraction of wild-type growth that a deletion must retain to be
# considered a viable engineering target (not just a lethal knockout).
DEFAULT_MIN_GROWTH_FRACTION = 0.10

# Minimum fold-increase in lanthanophore proxy flux (vs wild-type) required
# to flag a deletion as a positive candidate.
DEFAULT_MIN_FLUX_FOLD = 1.1


class FBAGeneDeletionLanthanophoreSkill(BaseSkill):
    """
    Identify gene deletions that redirect carbon flux to lanthanophore biosynthesis.

    Uses COBRApy single-gene deletion analysis combined with a lanthanophore
    proxy reaction to score every model gene for its effect on both growth rate
    and siderophore/hydroxamate flux.

    Examples:
        >>> skill = FBAGeneDeletionLanthanophoreSkill()
        >>> result = skill.execute(
        ...     model_path="data/processed/models/cobrapy/SAMN31331780_gapfilled_model.xml",
        ...     medium="MP",
        ...     min_growth_fraction=0.10,
        ... )
        >>> result["success"]
        True
        >>> "candidates" in result["data"]
        True
    """

    def __init__(self, base_dir: Optional[Path] = None):
        """
        Initialise skill.

        Args:
            base_dir: Repository root. Defaults to the standard project layout.
        """
        super().__init__()
        self.base_dir = base_dir or Path(__file__).parent.parent.parent.parent.parent

    def get_metadata(self) -> SkillMetadata:
        """Return skill metadata."""
        return SkillMetadata(
            name="fba-gene-knockout-lanthanophore",
            description=(
                "FBA single-gene deletion screen to identify knockouts that "
                "increase carbon flux toward lanthanophore (methylolanthanin) "
                "biosynthesis in M. extorquens AM1"
            ),
            category="analysis",
            requires_database=False,
            requires_internet=False,
            parameters=[
                SkillParameter(
                    name="model_path",
                    type="str",
                    description=(
                        "Path to SBML metabolic model (.xml). "
                        "Defaults to the gapfilled SAMN31331780 model."
                    ),
                    required=False,
                    default=None,
                ),
                SkillParameter(
                    name="medium",
                    type="str",
                    description=(
                        "Medium identifier for exchange constraints. "
                        "Use 'MP' for standard MP medium or 'MP_low_Fe' for "
                        "iron-limited conditions that naturally induce lanthanophore."
                    ),
                    required=False,
                    default="MP",
                ),
                SkillParameter(
                    name="min_growth_fraction",
                    type="float",
                    description=(
                        "Minimum retained growth as fraction of wild-type (0-1). "
                        "Deletions below this threshold are classified as lethal "
                        "and excluded from the candidate list."
                    ),
                    required=False,
                    default=DEFAULT_MIN_GROWTH_FRACTION,
                ),
                SkillParameter(
                    name="min_flux_fold",
                    type="float",
                    description=(
                        "Minimum fold-increase in lanthanophore proxy flux vs "
                        "wild-type for a deletion to be flagged as a candidate."
                    ),
                    required=False,
                    default=DEFAULT_MIN_FLUX_FOLD,
                ),
                SkillParameter(
                    name="output_tsv",
                    type="str",
                    description=(
                        "Optional path to write ranked candidates as TSV. "
                        "If omitted, results are returned in-memory only."
                    ),
                    required=False,
                    default=None,
                ),
            ],
            examples=[
                "fba-gene-knockout-lanthanophore",
                "fba-gene-knockout-lanthanophore --medium MP_low_Fe",
                (
                    "fba-gene-knockout-lanthanophore "
                    "--model_path data/processed/models/cobrapy/SAMN31331780_gapfilled_model.xml "
                    "--min_growth_fraction 0.20 "
                    "--output_tsv outputs/lanthanophore_ko_candidates.tsv"
                ),
            ],
            dependencies=["GEMsemblerAgent"],
            triggers=[
                "gene deletion lanthanophore",
                "knockout lanthanophore",
                "fba gene deletion",
                "drive carbon lanthanophore",
                "lanthanophore biosynthesis genes",
            ],
            workflow_stage="planning",
            supports_parallel=True,
            validate_outputs=True,
            expected_outputs=[
                "gene_id",
                "gene_name",
                "growth_fraction",
                "lanthanophore_flux_wt",
                "lanthanophore_flux_ko",
                "flux_fold_change",
                "status",
            ],
        )

    # ------------------------------------------------------------------
    # Public execute
    # ------------------------------------------------------------------

    def execute(
        self,
        model_path: Optional[str] = None,
        medium: str = "MP",
        min_growth_fraction: float = DEFAULT_MIN_GROWTH_FRACTION,
        min_flux_fold: float = DEFAULT_MIN_FLUX_FOLD,
        output_tsv: Optional[str] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """
        Run the FBA gene deletion screen.

        Args:
            model_path: Path to SBML model.
            medium: Medium identifier ('MP' or 'MP_low_Fe').
            min_growth_fraction: Minimum retained growth fraction (0-1).
            min_flux_fold: Minimum lanthanophore flux fold-increase to flag candidate.
            output_tsv: Optional output path for ranked TSV.

        Returns:
            Dict with:
                success: bool
                data:
                    wt_growth_rate: float  (1/h wild-type)
                    wt_lanthanophore_flux: float
                    proxy_reaction_added: bool
                    candidates: List[Dict]  (ranked, filtered)
                    all_deletions: List[Dict]  (unfiltered full screen)
                    num_genes_screened: int
                    num_candidates: int
                metadata:
                    model_path: str
                    medium: str
                    min_growth_fraction: float
                    min_flux_fold: float
        """
        try:
            import cobra  # noqa: PLC0415
        except ImportError:
            return {
                "success": False,
                "error": (
                    "COBRApy is required. Install with: "
                    "uv add cobra"
                ),
            }

        # ---- resolve model path ------------------------------------------------
        resolved_model_path = self._resolve_model_path(model_path)
        if resolved_model_path is None or not resolved_model_path.exists():
            return {
                "success": False,
                "error": (
                    f"Model file not found: {resolved_model_path}. "
                    "Run reconstruct-model first or specify --model_path."
                ),
            }

        # ---- load model --------------------------------------------------------
        print(f"  Loading model: {resolved_model_path.name}")
        model = cobra.io.read_sbml_model(str(resolved_model_path))

        # ---- apply medium constraints ------------------------------------------
        model = self._apply_medium(model, medium)

        # ---- add lanthanophore proxy reaction if absent ------------------------
        proxy_reaction_added, proxy_rxn_id = self._ensure_proxy_reaction(model)

        # ---- wild-type reference -----------------------------------------------
        with model:
            wt_solution = model.optimize()
            wt_growth = wt_solution.objective_value if wt_solution.status == "optimal" else 0.0

        wt_lanthanophore_flux = self._get_lanthanophore_flux(model, proxy_rxn_id)

        if wt_growth <= 0.0:
            return {
                "success": False,
                "error": (
                    f"Wild-type model does not grow on medium '{medium}' "
                    f"(growth={wt_growth:.4f}). Check medium constraints or model."
                ),
            }

        print(
            f"  WT growth={wt_growth:.4f} 1/h, "
            f"lanthanophore proxy flux={wt_lanthanophore_flux:.4f}"
        )

        # ---- single-gene deletion screen ---------------------------------------
        print(f"  Screening {len(model.genes)} genes...")
        all_deletions = self._run_gene_deletion_screen(
            model=model,
            proxy_rxn_id=proxy_rxn_id,
            wt_growth=wt_growth,
            wt_lanthanophore_flux=wt_lanthanophore_flux,
        )

        # ---- filter and rank ---------------------------------------------------
        candidates = self._filter_and_rank(
            all_deletions,
            min_growth_fraction=min_growth_fraction,
            min_flux_fold=min_flux_fold,
        )

        # ---- optional TSV output -----------------------------------------------
        if output_tsv and candidates:
            self._write_tsv(candidates, Path(output_tsv))

        return {
            "success": True,
            "data": {
                "wt_growth_rate": wt_growth,
                "wt_lanthanophore_flux": wt_lanthanophore_flux,
                "proxy_reaction_added": proxy_reaction_added,
                "candidates": candidates,
                "all_deletions": all_deletions,
                "num_genes_screened": len(all_deletions),
                "num_candidates": len(candidates),
            },
            "metadata": {
                "model_path": str(resolved_model_path),
                "medium": medium,
                "min_growth_fraction": min_growth_fraction,
                "min_flux_fold": min_flux_fold,
                "proxy_rxn_id": proxy_rxn_id,
            },
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _resolve_model_path(self, model_path: Optional[str]) -> Optional[Path]:
        """Return resolved model path, falling back to the default gapfilled model."""
        if model_path:
            return Path(model_path)
        # Default: gapfilled model for SAMN31331780
        default = (
            self.base_dir
            / "data"
            / "processed"
            / "models"
            / "cobrapy"
            / "SAMN31331780_gapfilled_model.xml"
        )
        return default

    def _apply_medium(self, model: Any, medium: str) -> Any:
        """
        Apply exchange constraints for the given medium.

        For 'MP_low_Fe', use the standard MP constraints but restrict
        the iron exchange to 1 µM (low-iron lanthanophore-inducing condition).

        Args:
            model: COBRApy Model object.
            medium: Medium identifier.

        Returns:
            Model with updated medium constraints.
        """
        # Base MP medium exchange reactions (standard open boundary -1000/1000)
        # The model's default medium is used as-is; for MP_low_Fe we tighten iron.
        if medium == "MP_low_Fe":
            # Restrict iron uptake to simulate 1 µM Fe limitation
            for rxn in model.exchanges:
                met_ids = [m.id for m in rxn.metabolites]
                if any("fe2" in m.lower() or "fe3" in m.lower() for m in met_ids):
                    rxn.lower_bound = -0.001  # ~1 µM equivalent flux restriction
        # For plain 'MP' or unknown IDs, use model defaults (already constrained
        # to the MP medium by the reconstruction pipeline).
        return model

    def _ensure_proxy_reaction(self, model: Any) -> tuple[bool, str]:
        """
        Add a lanthanophore proxy demand reaction if no siderophore reaction exists.

        Searches the model for existing siderophore / hydroxamate reactions first.
        If found, returns that reaction's ID. Otherwise adds LANTHANOPHORE_DEMAND.

        Args:
            model: COBRApy Model object (modified in-place).

        Returns:
            (proxy_reaction_added, proxy_rxn_id)
        """
        import cobra  # noqa: PLC0415

        # 1. Look for existing siderophore reactions in the model
        siderophore_keywords = [
            "siderophore", "hydroxamate", "aerobactin", "enterobactin",
            "pyoverdine", "methylolanthanin", "iuca", "iucc",
        ]
        for rxn in model.reactions:
            rxn_id_lower = rxn.id.lower()
            rxn_name_lower = rxn.name.lower()
            if any(kw in rxn_id_lower or kw in rxn_name_lower for kw in siderophore_keywords):
                return False, rxn.id

        # 2. No existing reaction — add the proxy demand reaction
        proxy_id = "LANTHANOPHORE_DEMAND"
        if proxy_id in [r.id for r in model.reactions]:
            return False, proxy_id

        rxn = cobra.Reaction(proxy_id)
        rxn.name = "Lanthanophore (methylolanthanin) proxy demand"
        rxn.lower_bound = 0.0
        rxn.upper_bound = 1000.0

        # Add metabolites, creating any that are missing from the model
        stoich: Dict[Any, float] = {}
        met_stoich = PROXY_RXNS["LANTHANOPHORE_DEMAND"]
        for met_id, coeff in met_stoich.items():
            if met_id in model.metabolites:
                stoich[model.metabolites.get_by_id(met_id)] = coeff
            else:
                # Create a stub metabolite so FBA can still route flux
                new_met = cobra.Metabolite(
                    met_id,
                    name=met_id.replace("_c", "").replace("_", "-"),
                    compartment="c",
                )
                stoich[new_met] = coeff

        rxn.add_metabolites(stoich)
        model.add_reactions([rxn])

        return True, proxy_id

    def _get_lanthanophore_flux(self, model: Any, proxy_rxn_id: str) -> float:
        """
        Return the flux through the lanthanophore proxy reaction in a fresh FBA.

        Args:
            model: COBRApy Model object.
            proxy_rxn_id: Reaction ID of the proxy reaction.

        Returns:
            Proxy flux value (mmol/gDW/h).
        """
        with model:
            sol = model.optimize()
            if sol.status != "optimal":
                return 0.0
            fluxes = sol.fluxes
            if proxy_rxn_id in fluxes:
                return float(fluxes[proxy_rxn_id])
            return 0.0

    def _run_gene_deletion_screen(
        self,
        model: Any,
        proxy_rxn_id: str,
        wt_growth: float,
        wt_lanthanophore_flux: float,
    ) -> List[Dict[str, Any]]:
        """
        Perform a single-gene deletion screen using COBRApy.

        For each gene:
        1. Delete the gene and its associated GPR-constrained reactions.
        2. Optimise for growth (biomass objective).
        3. Record growth rate and lanthanophore proxy flux.

        Args:
            model: COBRApy Model object.
            proxy_rxn_id: Reaction ID for the lanthanophore proxy.
            wt_growth: Wild-type growth rate (1/h).
            wt_lanthanophore_flux: Wild-type lanthanophore proxy flux.

        Returns:
            List of dicts, one per gene, with deletion effect statistics.
        """
        results = []

        for gene in model.genes:
            with model:
                # Knock out the gene (sets reaction bounds to 0 where GPR requires it)
                gene.knock_out()

                sol = model.optimize()
                ko_growth = (
                    sol.objective_value if sol.status == "optimal" else 0.0
                )
                ko_lanthanophore = (
                    float(sol.fluxes.get(proxy_rxn_id, 0.0))
                    if sol.status == "optimal"
                    else 0.0
                )

            growth_fraction = ko_growth / wt_growth if wt_growth > 0 else 0.0
            lanthanophore_fold = (
                ko_lanthanophore / wt_lanthanophore_flux
                if wt_lanthanophore_flux > 1e-9
                else float("inf") if ko_lanthanophore > 1e-9 else 1.0
            )

            results.append(
                {
                    "gene_id": gene.id,
                    "gene_name": gene.name or gene.id,
                    "growth_fraction": round(growth_fraction, 4),
                    "ko_growth_rate": round(ko_growth, 4),
                    "lanthanophore_flux_wt": round(wt_lanthanophore_flux, 6),
                    "lanthanophore_flux_ko": round(ko_lanthanophore, 6),
                    "flux_fold_change": round(lanthanophore_fold, 4),
                    "status": self._classify_deletion(growth_fraction, lanthanophore_fold),
                }
            )

        return results

    def _classify_deletion(
        self, growth_fraction: float, flux_fold: float
    ) -> str:
        """
        Classify a gene deletion by its growth and flux impact.

        Categories:
        - LETHAL: growth_fraction < 0.10
        - CANDIDATE: growth_fraction >= 0.10 AND flux_fold > 1.1
        - NEUTRAL: growth maintained, no flux improvement
        - ANTAGONIST: growth maintained but lanthanophore flux decreases

        Args:
            growth_fraction: Retained growth as fraction of wild-type.
            flux_fold: Lanthanophore flux relative to wild-type.

        Returns:
            Category string.
        """
        if growth_fraction < DEFAULT_MIN_GROWTH_FRACTION:
            return "LETHAL"
        if flux_fold >= DEFAULT_MIN_FLUX_FOLD:
            return "CANDIDATE"
        if flux_fold < 1.0:
            return "ANTAGONIST"
        return "NEUTRAL"

    def _filter_and_rank(
        self,
        all_deletions: List[Dict[str, Any]],
        min_growth_fraction: float,
        min_flux_fold: float,
    ) -> List[Dict[str, Any]]:
        """
        Filter to viable candidates and rank by lanthanophore flux fold-change.

        Viable candidates must:
        1. Retain >= min_growth_fraction of wild-type growth (not lethal).
        2. Show >= min_flux_fold increase in lanthanophore proxy flux.

        Ranked descending by flux_fold_change, then ascending by growth penalty
        (prefer deletions that retain more growth for equal flux gain).

        Args:
            all_deletions: Full deletion screen results.
            min_growth_fraction: Minimum retained growth fraction.
            min_flux_fold: Minimum lanthanophore flux fold-increase.

        Returns:
            Ranked list of candidate dicts.
        """
        candidates = [
            d
            for d in all_deletions
            if d["growth_fraction"] >= min_growth_fraction
            and d["flux_fold_change"] >= min_flux_fold
        ]

        # Primary sort: highest flux fold-change; secondary: highest retained growth
        candidates.sort(
            key=lambda d: (d["flux_fold_change"], d["growth_fraction"]),
            reverse=True,
        )

        # Add rank
        for i, c in enumerate(candidates, start=1):
            c["rank"] = i

        return candidates

    def _write_tsv(self, candidates: List[Dict[str, Any]], path: Path) -> None:
        """
        Write ranked candidates to a TSV file.

        Args:
            candidates: Ranked candidate list.
            path: Output file path.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        columns = [
            "rank", "gene_id", "gene_name", "growth_fraction",
            "ko_growth_rate", "lanthanophore_flux_wt",
            "lanthanophore_flux_ko", "flux_fold_change", "status",
        ]
        with path.open("w") as fh:
            fh.write("\t".join(columns) + "\n")
            for row in candidates:
                fh.write("\t".join(str(row.get(c, "")) for c in columns) + "\n")
        print(f"  Wrote {len(candidates)} candidates to {path}")
