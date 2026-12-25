#!/usr/bin/env python3
"""
Add CHEBI labels to MP_plus recommendation files.

This script adds human-readable compound names next to CHEBI IDs in the
recommendation TSV files for easier interpretation.
"""

import pandas as pd
from pathlib import Path

# Manual CHEBI ID to label mapping (from database lookup)
CHEBI_LABELS = {
    'CHEBI:38873': 'prothiofos',  # ⚠️ Organophosphate PESTICIDE - NOT SUITABLE
    'CHEBI:75288': 'dichlorprop',  # ⚠️ HERBICIDE - NOT SUITABLE
    'CHEBI:52090': 'methoxide',  # CH3O- (deprotonated methanol)
    'CHEBI:145116': 'nicotinic-d4 acid',  # Deuterated niacin
    'CHEBI:17154': 'nicotinamide',  # NAD+ precursor (already labeled)
    'CHEBI:58442': 'pyrroloquinoline quinone',  # PQQ (already labeled)
    'CHEBI:3312': 'calcium chloride',  # CaCl2 (already labeled)
    'CHEBI:16738': 'citric acid',  # Reference compound
    'CHEBI:15940': 'nicotinic acid',  # Niacin
    'CHEBI:17790': 'methanol',  # Reference compound
}

# Flag problematic compounds
UNSUITABLE_COMPOUNDS = {
    'CHEBI:38873': 'Organophosphate pesticide - toxic, not suitable for growth media',
    'CHEBI:75288': 'Herbicide - toxic, not suitable for growth media',
}


def add_labels_to_additional_tsv(input_file: Path, output_file: Path):
    """Add label column to recommendations_additional.tsv."""
    df = pd.read_csv(input_file, sep='\t')

    # Add label column after chebi_id
    labels = []
    warnings = []

    for idx, row in df.iterrows():
        chebi_id = row['chebi_id']

        if pd.isna(chebi_id) or chebi_id == 'N/A':
            labels.append('N/A')
            warnings.append('')
        else:
            label = CHEBI_LABELS.get(chebi_id, 'Unknown')
            labels.append(label)

            # Check if unsuitable
            if chebi_id in UNSUITABLE_COMPOUNDS:
                warnings.append(f'⚠️ {UNSUITABLE_COMPOUNDS[chebi_id]}')
            else:
                warnings.append('')

    # Insert label column after chebi_id
    chebi_col_idx = df.columns.get_loc('chebi_id')
    df.insert(chebi_col_idx + 1, 'chebi_label', labels)
    df.insert(chebi_col_idx + 2, 'suitability_warning', warnings)

    # Save
    df.to_csv(output_file, sep='\t', index=False)
    print(f'✓ Updated: {output_file.name}')
    print('  Added chebi_label and suitability_warning columns')

    # Report unsuitable compounds
    unsuitable_count = sum(1 for w in warnings if w)
    if unsuitable_count > 0:
        print(f'  ⚠️  Found {unsuitable_count} UNSUITABLE compounds (pesticides/herbicides)')


def add_labels_to_alternates_tsv(input_file: Path, output_file: Path):
    """Add label column to recommendations_alternates.tsv."""
    df = pd.read_csv(input_file, sep='\t')

    # Add label columns
    labels = []
    current_labels = []
    warnings = []

    for idx, row in df.iterrows():
        chebi_id = row['chebi_id']
        current_form = row.get('current_form', '')

        # Alternate label
        if pd.isna(chebi_id) or chebi_id == 'N/A':
            labels.append('N/A')
            warnings.append('')
        else:
            label = CHEBI_LABELS.get(chebi_id, 'Unknown')
            labels.append(label)

            if chebi_id in UNSUITABLE_COMPOUNDS:
                warnings.append(f'⚠️ {UNSUITABLE_COMPOUNDS[chebi_id]}')
            else:
                warnings.append('')

        # Current form label (from current_form text)
        current_labels.append(current_form)  # Already has the name

    # Insert columns
    chebi_col_idx = df.columns.get_loc('chebi_id')
    df.insert(chebi_col_idx + 1, 'chebi_label', labels)
    df.insert(chebi_col_idx + 2, 'suitability_warning', warnings)

    # Save
    df.to_csv(output_file, sep='\t', index=False)
    print(f'✓ Updated: {output_file.name}')
    print('  Added chebi_label and suitability_warning columns')

    unsuitable_count = sum(1 for w in warnings if w)
    if unsuitable_count > 0:
        print(f'  ⚠️  Found {unsuitable_count} UNSUITABLE compounds (pesticides/herbicides)')


def add_labels_to_analogy_details_tsv(input_file: Path, output_file: Path):
    """Add label column to analogy_discovery_details.tsv."""
    df = pd.read_csv(input_file, sep='\t')

    # Add label column
    labels = []
    warnings = []

    for idx, row in df.iterrows():
        chebi_id = row['chebi_id']

        if pd.isna(chebi_id):
            labels.append('Unknown')
            warnings.append('')
        else:
            label = CHEBI_LABELS.get(chebi_id, 'Unknown')
            labels.append(label)

            if chebi_id in UNSUITABLE_COMPOUNDS:
                warnings.append(f'⚠️ {UNSUITABLE_COMPOUNDS[chebi_id]}')
            else:
                warnings.append('')

    # Insert columns
    chebi_col_idx = df.columns.get_loc('chebi_id')
    df.insert(chebi_col_idx + 1, 'chebi_label', labels)
    df.insert(chebi_col_idx + 2, 'suitability_warning', warnings)

    # Save
    df.to_csv(output_file, sep='\t', index=False)
    print(f'✓ Updated: {output_file.name}')

    unsuitable_count = sum(1 for w in warnings if w)
    if unsuitable_count > 0:
        print(f'  ⚠️  Found {unsuitable_count} UNSUITABLE compounds')


def create_filtered_recommendations(input_file: Path, output_file: Path):
    """Create filtered version excluding unsuitable compounds."""
    df = pd.read_csv(input_file, sep='\t')

    # Filter out unsuitable
    if 'suitability_warning' in df.columns:
        df_filtered = df[df['suitability_warning'] == ''].copy()
        removed = len(df) - len(df_filtered)

        df_filtered.to_csv(output_file, sep='\t', index=False)
        print(f'✓ Created filtered file: {output_file.name}')
        print(f'  Kept {len(df_filtered)} suitable, removed {removed} unsuitable')
    else:
        print(f'  No filtering needed for {input_file.name}')


def main():
    """Main entry point."""
    output_dir = Path('data/designs/MP_plus/MP_plus_v7')

    print('='*70)
    print('Adding CHEBI Labels to MP_plus_v7 Recommendations')
    print('='*70)
    print()

    # Process files
    files_to_update = [
        ('recommendations_additional.tsv', add_labels_to_additional_tsv),
        ('recommendations_alternates.tsv', add_labels_to_alternates_tsv),
        ('analogy_discovery_details.tsv', add_labels_to_analogy_details_tsv),
    ]

    for filename, update_func in files_to_update:
        input_file = output_dir / filename
        output_file = output_dir / filename  # Overwrite

        if input_file.exists():
            print(f'\nProcessing {filename}...')
            update_func(input_file, output_file)
        else:
            print(f'\n⚠️  File not found: {filename}')

    # Create filtered versions
    print('\n' + '='*70)
    print('Creating Filtered Versions (Excluding Pesticides/Herbicides)')
    print('='*70)
    print()

    for filename in ['recommendations_additional.tsv', 'recommendations_alternates.tsv']:
        input_file = output_dir / filename
        output_file = output_dir / filename.replace('.tsv', '_FILTERED.tsv')

        if input_file.exists():
            print(f'\nFiltering {filename}...')
            create_filtered_recommendations(input_file, output_file)

    print('\n' + '='*70)
    print('Summary')
    print('='*70)
    print()
    print('✓ Labels added to all TSV files')
    print('✓ Suitability warnings flagged')
    print('✓ Filtered versions created (excluding pesticides/herbicides)')
    print()
    print('⚠️  IMPORTANT: 2 compounds flagged as UNSUITABLE:')
    print('   - CHEBI:38873 (prothiofos): Organophosphate pesticide')
    print('   - CHEBI:75288 (dichlorprop): Herbicide')
    print()
    print('These were discovered due to high structural similarity to citrate')
    print('(phosphate/carboxylate groups) but are NOT biologically appropriate.')
    print()
    print('Recommendation: Use the _FILTERED.tsv files for experimental work.')
    print()


if __name__ == '__main__':
    main()
