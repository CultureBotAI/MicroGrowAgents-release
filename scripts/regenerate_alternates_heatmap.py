#!/usr/bin/env python3
"""
Regenerate ingredient roles heatmap for v13 alternates with proper labeling.

Each alternate (except "Omit PQQ") should show the original ingredient being replaced
in gray text below the main label.
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

# Configure matplotlib for proper text rendering
plt.rcParams['svg.fonttype'] = 'none'
plt.rcParams['pdf.fonttype'] = 42

def create_alternates_heatmap_with_replacements(
    alternates_tsv: Path,
    output_dir: Path,
    output_prefix: str = "ingredient_roles_heatmap_v13_alternates_media"
):
    """
    Create ingredient roles heatmap for alternates showing original ingredients.

    Args:
        alternates_tsv: Path to recommendations_alternates_v13.tsv
        output_dir: Output directory
        output_prefix: Prefix for output files
    """
    # Read alternates data
    df = pd.read_csv(alternates_tsv, sep='\t')

    # Create ingredient role categories
    # Media components (as opposed to cellular/metabolic roles)
    roles = {
        'Cofactor': ['PQQ', 'PQQH2', 'Omit PQQ'],
        'Trace Metal': ['CoCl2', 'Cyanocobalamin', 'MnCl2'],
        'Nitrogen Source': ['(NH4)2SO4', 'NH4Cl + Na2SO4', 'Urea'],
        'Carbon Source': ['Succinate', 'Malate']
    }

    # Build matrix: rows = ingredients, columns = role categories
    ingredients = []
    original_ingredients = []
    role_matrix = []

    for _, row in df.iterrows():
        replacement = row['Replacement']
        original = row['Original']

        ingredients.append(replacement)
        original_ingredients.append(original)

        # Determine which roles this ingredient fills
        ingredient_roles = []
        for role_category, role_ingredients in roles.items():
            # Check if ingredient or original matches
            if replacement in role_ingredients or original in role_ingredients:
                ingredient_roles.append(1)
            else:
                ingredient_roles.append(0)

        role_matrix.append(ingredient_roles)

    # Convert to DataFrame
    heatmap_df = pd.DataFrame(
        role_matrix,
        index=ingredients,
        columns=list(roles.keys())
    )

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 8), dpi=300)

    # Create heatmap
    sns.heatmap(
        heatmap_df,
        annot=False,
        cmap=['white', '#4472C4'],  # White for 0, blue for 1
        cbar=False,
        linewidths=1.5,
        linecolor='#CCCCCC',
        square=True,
        ax=ax
    )

    # Customize y-axis labels with original ingredient in gray below
    ytick_labels = []
    for i, (ingredient, original) in enumerate(zip(ingredients, original_ingredients)):
        if ingredient == "Omit PQQ (test endogenous sufficiency)":
            # Shorten and no replacement text
            ytick_labels.append("Omit PQQ")
        else:
            # Shorten ingredient name if too long
            short_ingredient = ingredient
            if len(short_ingredient) > 40:
                short_ingredient = short_ingredient[:37] + "..."
            ytick_labels.append(f"{short_ingredient}\n(replaces: {original})")

    ax.set_yticklabels(ytick_labels, fontsize=9, rotation=0, va='center')

    # Manually color the replacement text in gray
    for i, label in enumerate(ax.get_yticklabels()):
        text = label.get_text()
        if '\n' in text and '(replaces:' in text:
            # Split into main text and replacement text
            main_text, replace_text = text.split('\n')
            # Update label with formatted text
            label.set_text(main_text)
            # Add gray text below
            ax.text(
                -0.15, i + 0.5,
                replace_text,
                fontsize=7,
                color='#666666',
                ha='right',
                va='top',
                transform=ax.get_yaxis_transform()
            )

    # Customize x-axis labels
    ax.set_xticklabels(
        ax.get_xticklabels(),
        fontsize=10,
        rotation=45,
        ha='right'
    )

    # Title
    ax.set_title(
        'Ingredient Roles — Alternates (Media Components)',
        fontsize=14,
        fontweight='bold',
        pad=15
    )

    # Remove axis labels
    ax.set_xlabel('')
    ax.set_ylabel('')

    # Adjust layout
    plt.tight_layout()

    # Save outputs
    saved_files = []
    for ext in ['png', 'pdf']:
        output_path = output_dir / f'{output_prefix}.{ext}'
        plt.savefig(
            output_path,
            dpi=300,
            bbox_inches='tight',
            facecolor='white',
            pad_inches=0.2
        )
        print(f"✓ Saved: {output_path}")
        saved_files.append(output_path)

    plt.close()
    return saved_files


def main():
    """Generate updated alternates heatmap."""
    base_dir = Path(__file__).parent.parent

    # Input file
    alternates_tsv = base_dir / "data" / "designs" / "MP_plus" / "MP_plus_v13_agentic" / "recommendations_alternates_v13.tsv"

    # Output directory
    output_dir = base_dir / "data" / "designs" / "MP_plus" / "MP_plus_v13_agentic"

    print("=" * 80)
    print("REGENERATING ALTERNATES HEATMAP")
    print("=" * 80)
    print(f"\nInput: {alternates_tsv}")
    print(f"Output: {output_dir}\n")

    saved_files = create_alternates_heatmap_with_replacements(
        alternates_tsv,
        output_dir
    )

    print("\n" * 80)
    print("COMPLETE!")
    print("=" * 80)
    print("\nUpdates:")
    print("  • Each alternate shows original ingredient in gray text below")
    print("  • Exception: 'Omit PQQ' has no replacement text")
    print("\nSaved files:")
    for f in saved_files:
        print(f"  • {f}")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    main()
