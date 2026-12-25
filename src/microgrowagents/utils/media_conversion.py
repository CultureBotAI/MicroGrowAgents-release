"""
Convert MP medium format to COBRApy exchange reaction constraints.

This utility converts medium compositions from the database format
(ingredient IDs and concentrations) to COBRApy exchange reaction bounds
suitable for flux balance analysis (FBA).
"""

from pathlib import Path
from typing import Dict, Optional, Tuple

import duckdb


class MediaConverter:
    """Convert media formulations to COBRA exchange constraints."""

    # Mapping from common chemical identifiers to BiGG/ModelSEED exchange reaction IDs
    # This is a starter mapping that should be expanded based on actual models
    COMPOUND_MAPPING = {
        # NOTE: CHEBI IDs verified against the KG-Microbe node table (names in
        # comments match the CHEBI id). Several were previously wrong compounds
        # entirely (e.g. copper->nickel, magnesium->sodium, isoleucine->scopolamine)
        # or collided (F601). Corrected 2026-07-03.
        # Carbon sources
        "CHEBI:17234": "EX_glc__D_e",      # D-glucose
        "CHEBI:17790": "EX_meoh_e",        # methanol
        "CHEBI:16526": "EX_co2_e",         # carbon dioxide
        "CHEBI:15740": "EX_for_e",         # formate  (was 30881 = xanthine-8-carboxylic acid)
        "CHEBI:16236": "EX_etoh_e",        # ethanol

        # Nitrogen sources
        "CHEBI:28938": "EX_nh4_e",         # ammonium  (was 17790 = methanol)
        "CHEBI:17632": "EX_no3_e",         # nitrate  (was 16134 = ammonia)
        "CHEBI:16301": "EX_no2_e",         # nitrite

        # Sulfur sources
        "CHEBI:16189": "EX_so4_e",         # sulfate

        # Phosphate
        "CHEBI:26020": "EX_pi_e",          # phosphate
        "CHEBI:18367": "EX_pi_e",          # phosphate (alternative)

        # Oxygen
        "CHEBI:15379": "EX_o2_e",          # oxygen (dioxygen)

        # Trace metals (divalent cations)
        "CHEBI:29033": "EX_fe2_e",         # iron(II) / ferrous
        "CHEBI:29034": "EX_fe3_e",         # iron(III) / ferric
        "CHEBI:29036": "EX_cu2_e",         # copper(II)  (was 49786 = nickel(2+))
        "CHEBI:29105": "EX_zn2_e",         # zinc(2+)
        "CHEBI:29035": "EX_mn2_e",         # manganese(II)  (was 25107 = magnesium atom)
        "CHEBI:18420": "EX_mg2_e",         # magnesium(2+)  (was 29101 = sodium(1+))
        "CHEBI:29108": "EX_ca2_e",         # calcium(2+)
        # cobalt: was CHEBI:27638 (cobalt atom) -> EX_co2_e, but EX_co2_e is the
        # CO2 exchange. The AM1 consensus model has R_EX_cobalt2_e ("Co2+ exchange",
        # metabolite cobalt2_e); use that + the Co(2+) CHEBI, matching the other
        # divalent-cation entries.
        "CHEBI:48828": "EX_cobalt2_e",     # cobalt(II)
        "CHEBI:36264": "EX_mobd_e",        # molybdate  (was 29412 = oxonium)

        # Vitamins
        "CHEBI:18385": "EX_thm_e",         # thiamine (B1)
        "CHEBI:17015": "EX_ribflv_e",      # riboflavin (B2)
        "CHEBI:15940": "EX_nac_e",         # nicotinic acid (B3)  (was 17154 = nicotinamide)
        "CHEBI:46905": "EX_pnto__R_e",     # pantothenate (B5)
        "CHEBI:16410": "EX_pydam_e",       # pyridoxamine (B6)  (was 17015 = riboflavin)
        "CHEBI:15956": "EX_btn_e",         # biotin (B7)
        "CHEBI:27470": "EX_fol_e",         # folate (B9)
        "CHEBI:17439": "EX_cbl1_e",        # cobalamin (B12)

        # Amino acids
        "CHEBI:16977": "EX_ala__L_e",      # L-alanine  (was 16449 = DL-alanine)
        "CHEBI:16467": "EX_arg__L_e",      # L-arginine
        "CHEBI:17196": "EX_asn__L_e",      # L-asparagine  (was 17053 = L-aspartic acid)
        "CHEBI:17053": "EX_asp__L_e",      # L-aspartate
        "CHEBI:17561": "EX_cys__L_e",      # L-cysteine
        "CHEBI:18050": "EX_gln__L_e",      # L-glutamine  (was 16015 = L-glutamic acid)
        "CHEBI:16015": "EX_glu__L_e",      # L-glutamate
        "CHEBI:15428": "EX_gly_e",         # glycine
        "CHEBI:15971": "EX_his__L_e",      # L-histidine
        "CHEBI:17191": "EX_ile__L_e",      # L-isoleucine  (was 16794 = scopolamine)
        "CHEBI:15603": "EX_leu__L_e",      # L-leucine  (was 25017 = generic leucine)
        "CHEBI:18019": "EX_lys__L_e",      # L-lysine  (was 25094 = generic lysine)
        "CHEBI:16643": "EX_met__L_e",      # L-methionine
        "CHEBI:17295": "EX_phe__L_e",      # L-phenylalanine
        "CHEBI:17203": "EX_pro__L_e",      # L-proline
        "CHEBI:17115": "EX_ser__L_e",      # L-serine
        "CHEBI:16857": "EX_thr__L_e",      # L-threonine
        "CHEBI:16828": "EX_trp__L_e",      # L-tryptophan
        "CHEBI:17895": "EX_tyr__L_e",      # L-tyrosine
        "CHEBI:16414": "EX_val__L_e",      # L-valine
    }

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize media converter.

        Args:
            db_path: Path to DuckDB database. If None, uses default location.

        Example:
            >>> converter = MediaConverter()  # doctest: +SKIP
            >>> constraints = converter.get_exchange_constraints("MP")  # doctest: +SKIP
        """
        if db_path is None:
            db_path = Path("data/processed/microgrow.duckdb")
        self.db_path = Path(db_path)

    def get_medium_ingredients(
        self, medium_name: str
    ) -> list[Tuple[str, float, str]]:
        """
        Get ingredients and concentrations for a medium.

        Args:
            medium_name: Name of the medium (e.g., "MP")

        Returns:
            List of tuples: (ingredient_id, concentration_mmol, compound_name)

        Example:
            >>> converter = MediaConverter()  # doctest: +SKIP
            >>> ingredients = converter.get_medium_ingredients("MP")  # doctest: +SKIP
        """
        with duckdb.connect(str(self.db_path)) as conn:
            result = conn.execute(
                """
                SELECT
                    mi.ingredient_id,
                    mi.mmol_per_liter,
                    i.name
                FROM media_ingredients mi
                JOIN media m ON mi.media_id = m.id
                JOIN ingredients i ON mi.ingredient_id = i.id
                WHERE m.name = ?
                AND mi.mmol_per_liter IS NOT NULL
                """,
                [medium_name],
            ).fetchall()

        return [(row[0], row[1], row[2]) for row in result]

    def map_to_exchange_reaction(
        self, ingredient_id: str, ingredient_name: str
    ) -> Optional[str]:
        """
        Map an ingredient to a COBRA exchange reaction ID.

        Args:
            ingredient_id: ChEBI, PubChem, or other identifier
            ingredient_name: Human-readable name

        Returns:
            Exchange reaction ID (e.g., "EX_glc__D_e") or None if not mapped

        Example:
            >>> converter = MediaConverter()  # doctest: +SKIP
            >>> rxn = converter.map_to_exchange_reaction("CHEBI:17234", "glucose")  # doctest: +SKIP
            >>> print(rxn)  # doctest: +SKIP
            EX_glc__D_e
        """
        # Direct mapping from compound ID
        if ingredient_id in self.COMPOUND_MAPPING:
            return self.COMPOUND_MAPPING[ingredient_id]

        # Try alternative IDs (e.g., if ID is PubChem, look up ChEBI in database)
        # This would require additional database queries - placeholder for now

        return None

    def mmol_to_flux_bound(
        self, concentration_mmol: float, uptake: bool = True
    ) -> float:
        """
        Convert concentration (mM) to flux bound (mmol/gDW/h).

        This is a simplified conversion. In reality, uptake rates depend on
        transporter kinetics, but for constraint-based modeling we typically
        set bounds based on availability.

        Args:
            concentration_mmol: Concentration in mmol/L
            uptake: If True, return negative bound (uptake). If False, positive (secretion)

        Returns:
            Flux bound in mmol/gDW/h

        Example:
            >>> converter = MediaConverter()  # doctest: +SKIP
            >>> bound = converter.mmol_to_flux_bound(10.0)  # doctest: +SKIP
            >>> print(bound)  # doctest: +SKIP
            -10.0
        """
        # Simple linear conversion: allow uptake up to concentration
        # Negative values indicate uptake in COBRApy
        flux = concentration_mmol if concentration_mmol > 0 else 1000.0

        # Cap at reasonable maximum (1000 mmol/gDW/h for unlimited)
        flux = min(flux, 1000.0)

        return -flux if uptake else flux

    def get_exchange_constraints(
        self, medium_name: str, default_bound: float = 1000.0
    ) -> Dict[str, float]:
        """
        Convert MP medium to COBRA exchange reaction bounds.

        Args:
            medium_name: Name of medium (e.g., "MP")
            default_bound: Default maximum uptake for unmapped compounds (mmol/gDW/h)

        Returns:
            Dictionary mapping exchange reaction IDs to lower bounds
            Example: {"EX_glc__D_e": -10.0, "EX_o2_e": -20.0, ...}

        Example:
            >>> converter = MediaConverter()  # doctest: +SKIP
            >>> constraints = converter.get_exchange_constraints("MP")  # doctest: +SKIP
            >>> print(constraints["EX_glc__D_e"])  # doctest: +SKIP
            -10.0
        """
        ingredients = self.get_medium_ingredients(medium_name)
        constraints = {}

        for ingredient_id, conc_mmol, ingredient_name in ingredients:
            # Map to exchange reaction
            exchange_rxn = self.map_to_exchange_reaction(
                ingredient_id, ingredient_name
            )

            if exchange_rxn:
                # Convert concentration to flux bound
                bound = self.mmol_to_flux_bound(conc_mmol)
                constraints[exchange_rxn] = bound
            else:
                # Log unmapped compounds for future expansion
                print(
                    f"⚠️  Unmapped compound: {ingredient_id} ({ingredient_name}) "
                    f"at {conc_mmol:.2f} mM"
                )

        # Add default oxygen if not specified (aerobic growth assumption)
        if "EX_o2_e" not in constraints:
            constraints["EX_o2_e"] = -default_bound

        return constraints

    def expand_compound_mapping(
        self, ingredient_id: str, exchange_rxn_id: str
    ) -> None:
        """
        Add a new compound mapping (for extending the mapping dictionary).

        Args:
            ingredient_id: ChEBI or other identifier
            exchange_rxn_id: COBRA exchange reaction ID

        Example:
            >>> converter = MediaConverter()  # doctest: +SKIP
            >>> converter.expand_compound_mapping("CHEBI:12345", "EX_custom_e")  # doctest: +SKIP
        """
        self.COMPOUND_MAPPING[ingredient_id] = exchange_rxn_id


def mp_medium_to_cobra_constraints(
    medium_name: str = "MP", db_path: Optional[Path] = None
) -> Dict[str, float]:
    """
    Convenience function to convert MP medium to COBRA constraints.

    Args:
        medium_name: Name of medium (default: "MP")
        db_path: Path to database (default: None, uses default path)

    Returns:
        Dictionary mapping exchange reaction IDs to bounds

    Example:
        >>> constraints = mp_medium_to_cobra_constraints("MP")  # doctest: +SKIP
        >>> print(len(constraints))  # doctest: +SKIP
        25
    """
    converter = MediaConverter(db_path)
    return converter.get_exchange_constraints(medium_name)
