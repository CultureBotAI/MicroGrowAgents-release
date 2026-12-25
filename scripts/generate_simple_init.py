#!/usr/bin/env python3
"""
Generate simple/__init__.py with correct class names from migrated skills.
"""

from pathlib import Path
import re

def get_class_name(file_path):
    """Extract class name from Python file."""
    content = file_path.read_text()
    match = re.search(r'^class (\w+Skill)\(BaseSkill\):', content, re.MULTILINE)
    return match.group(1) if match else None

# Base directory
base = Path("src/microgrowagents/skills")

# Categories to process
categories = {
    "core/knowledge": [],
    "core/genome": [],
    "core/modeling": [],
    "core/chemistry": [],
    "design/media": [],
    "design/doe": [],
    "design/validation": [],
    "analysis/experimental": [],
    "analysis/statistical": [],
}

# Collect all skills
for category in categories:
    category_path = base / category
    if category_path.exists():
        for py_file in sorted(category_path.glob("*.py")):
            if py_file.name.startswith("_"):
                continue
            class_name = get_class_name(py_file)
            if class_name:
                categories[category].append((py_file.stem, class_name))

# Generate __init__.py content
output = '''"""
Legacy import compatibility layer.

All skills have been migrated to new category structure:
- core/knowledge, core/genome, core/modeling, core/chemistry
- design/media, design/doe, design/validation
- analysis/experimental, analysis/statistical

This module re-exports skills from their new locations for backward compatibility.
"""

# Re-export from new locations for backward compatibility

'''

all_exports = []

for category, skills in categories.items():
    if not skills:
        continue

    output += f"# {category}\n"
    for module_name, class_name in skills:
        import_path = f"microgrowagents.skills.{category.replace('/', '.')}.{module_name}"
        output += f"from {import_path} import {class_name}\n"
        all_exports.append(class_name)
    output += "\n"

# Add __all__
output += "__all__ = [\n"
for category, skills in categories.items():
    if not skills:
        continue
    output += f"    # {category}\n"
    for _, class_name in skills:
        output += f'    "{class_name}",\n'
output += "]\n"

# Write file
output_file = base / "simple" / "__init__.py"
output_file.write_text(output)

print(f"✓ Generated {output_file}")
print(f"✓ Exported {len(all_exports)} skill classes")
