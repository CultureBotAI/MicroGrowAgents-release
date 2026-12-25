#!/usr/bin/env python3
"""
Generate professional logo graphics for MicroGrowAgents and CultureBotAI.

Creates multiple versions:
- Full logo with text
- Icon only (square)
- Horizontal banner
- Favicon (small icon)
"""

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Arc
import numpy as np
from pathlib import Path as PathLib


def draw_microgrow_icon(ax, center_x, center_y, scale=1.0):
    """Draw the MicroGrowAgents icon at specified position and scale."""
    primary_color = '#1976d2'  # Blue
    secondary_color = '#388e3c'  # Green
    accent_color = '#7b1fa2'  # Purple

    # Main cell body
    cell = FancyBboxPatch((center_x - 0.6*scale, center_y - 0.35*scale),
                          1.2*scale, 0.7*scale,
                          boxstyle="round,pad=0.15",
                          facecolor=primary_color, edgecolor='none', alpha=0.9)
    ax.add_patch(cell)

    # Flagella
    t = np.linspace(0, 2*np.pi, 100)
    for i, (x_off, y_off, phase) in enumerate([(-0.6, 0.25, 0), (-0.6, -0.25, np.pi)]):
        x_flag = center_x + x_off*scale - 0.6*scale*t/10
        y_flag = center_y + y_off*scale + 0.12*scale*np.sin(3*t + phase)
        ax.plot(x_flag, y_flag, color=primary_color, linewidth=4*scale, alpha=0.7)

    # DNA helix
    helix_x = np.linspace(center_x - 0.4*scale, center_x + 0.4*scale, 50)
    helix_y1 = center_y + 0.15*scale*np.sin(10*helix_x/scale)
    helix_y2 = center_y - 0.15*scale*np.sin(10*helix_x/scale)
    ax.plot(helix_x, helix_y1, color='white', linewidth=2*scale, alpha=0.9)
    ax.plot(helix_x, helix_y2, color='white', linewidth=2*scale, alpha=0.9)

    # Network nodes
    angles = np.linspace(0, 2*np.pi, 6, endpoint=False) + np.pi/6
    radius = 1.1*scale
    for angle in angles:
        x = center_x + radius * np.cos(angle)
        y = center_y + radius * np.sin(angle)
        circle = Circle((x, y), 0.15*scale, facecolor=secondary_color,
                       edgecolor='white', linewidth=2.5*scale, alpha=0.95, zorder=10)
        ax.add_patch(circle)
        ax.plot([center_x, x], [center_y, y],
               color=accent_color, linewidth=2*scale, alpha=0.4, zorder=1)


def create_microgrow_agents_logo(output_dir: PathLib):
    """Create MicroGrowAgents logo with microbe and network theme."""

    # Color scheme: scientific blues and greens
    primary_color = '#1976d2'  # Blue
    secondary_color = '#388e3c'  # Green

    # Icon only (square) - CREATE THIS FIRST
    fig, ax = plt.subplots(figsize=(4, 4), facecolor='white')
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 4)
    ax.axis('off')

    center_x, center_y = 2, 2

    # Background circle
    bg_circle = Circle((center_x, center_y), 1.5, facecolor='#f5f5f5',
                      edgecolor=primary_color, linewidth=4, alpha=1.0)
    ax.add_patch(bg_circle)

    # Draw the icon using shared function
    draw_microgrow_icon(ax, center_x, center_y, scale=1.0)

    plt.tight_layout()
    icon_path = output_dir / 'microgrowagents_icon.png'
    plt.savefig(icon_path, dpi=300, bbox_inches='tight',
                facecolor='white', pad_inches=0.1)
    plt.close()

    # Full logo with text - REUSE THE ICON
    from matplotlib import image

    fig, ax = plt.subplots(figsize=(12, 4), facecolor='white')
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 4)
    ax.axis('off')

    # Load and place the icon
    icon_img = image.imread(icon_path)
    # Place icon from 0 to 3 on x-axis, centered on y-axis
    ax.imshow(icon_img, extent=[0, 3, 0.5, 3.5], aspect='auto', zorder=10)

    # Text
    ax.text(3.5, 2.5, 'MicroGrow', fontsize=48, fontweight='bold',
           color=primary_color, va='center', family='sans-serif')
    ax.text(3.5, 1.5, 'Agents', fontsize=48, fontweight='bold',
           color=secondary_color, va='center', family='sans-serif')

    # Tagline
    ax.text(6.0, 0.5, 'AI-Powered Microbial Media Design', fontsize=14,
           color='#666666', va='center', family='sans-serif', style='italic')

    plt.tight_layout()
    plt.savefig(output_dir / 'microgrowagents_logo_full.png',
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

    # Small favicon (256x256) - just resize the icon
    from PIL import Image
    icon_image = Image.open(icon_path)
    favicon = icon_image.resize((256, 256), Image.Resampling.LANCZOS)
    favicon.save(output_dir / 'microgrowagents_favicon.png')

    print("✓ MicroGrowAgents logos created")


def create_culturebot_ai_logo(output_dir: PathLib):
    """Create CultureBotAI logo with robot and culture dish theme."""

    # Full logo with text
    fig, ax = plt.subplots(figsize=(12, 4), facecolor='white')
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 4)
    ax.axis('off')

    # Color scheme: tech blues and teals
    primary_color = '#0277bd'  # Deep blue
    secondary_color = '#00acc1'  # Teal
    accent_color = '#ffa726'  # Orange accent

    # Draw robot head
    center_x, center_y = 1.5, 2

    # Head (rounded rectangle)
    head = FancyBboxPatch((center_x - 0.5, center_y - 0.4), 1.0, 0.8,
                          boxstyle="round,pad=0.1",
                          facecolor=primary_color, edgecolor='white',
                          linewidth=3, alpha=0.9)
    ax.add_patch(head)

    # Eyes (circles)
    left_eye = Circle((center_x - 0.25, center_y + 0.1), 0.12,
                     facecolor=accent_color, edgecolor='white', linewidth=2)
    right_eye = Circle((center_x + 0.25, center_y + 0.1), 0.12,
                      facecolor=accent_color, edgecolor='white', linewidth=2)
    ax.add_patch(left_eye)
    ax.add_patch(right_eye)

    # Antenna
    ax.plot([center_x, center_x], [center_y + 0.4, center_y + 0.7],
           color=primary_color, linewidth=3)
    antenna_tip = Circle((center_x, center_y + 0.7), 0.08,
                        facecolor=secondary_color, edgecolor='white', linewidth=2)
    ax.add_patch(antenna_tip)

    # Mouth (smile arc)
    smile = Arc((center_x, center_y - 0.1), 0.5, 0.3, angle=0,
               theta1=200, theta2=340, color='white', linewidth=3)
    ax.add_patch(smile)

    # Culture dish below
    dish_y = center_y - 1.0
    dish = Circle((center_x, dish_y), 0.45, facecolor='white',
                 edgecolor=secondary_color, linewidth=3, alpha=0.9)
    ax.add_patch(dish)

    # Colonies in dish (small circles)
    colony_positions = [(center_x - 0.15, dish_y + 0.1),
                       (center_x + 0.2, dish_y),
                       (center_x - 0.1, dish_y - 0.15),
                       (center_x + 0.15, dish_y + 0.15)]
    colors_colonies = [accent_color, secondary_color, primary_color, accent_color]
    for pos, col in zip(colony_positions, colors_colonies):
        colony = Circle(pos, 0.08, facecolor=col, alpha=0.7)
        ax.add_patch(colony)

    # AI connection lines
    for pos in colony_positions[:2]:
        ax.plot([center_x, pos[0]], [center_y - 0.4, pos[1]],
               color=secondary_color, linewidth=1.5, alpha=0.4, linestyle='--')

    # Text
    ax.text(3.5, 2.5, 'CultureBot', fontsize=48, fontweight='bold',
           color=primary_color, va='center', family='sans-serif')
    ax.text(3.5, 1.5, 'AI', fontsize=48, fontweight='bold',
           color=secondary_color, va='center', family='sans-serif')

    # Tagline
    ax.text(6.0, 0.5, 'Automated Microbial Culture Intelligence', fontsize=14,
           color='#666666', va='center', family='sans-serif', style='italic')

    plt.tight_layout()
    plt.savefig(output_dir / 'culturebotai_logo_full.png',
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

    # Icon only (square)
    fig, ax = plt.subplots(figsize=(4, 4), facecolor='white')
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 4)
    ax.axis('off')

    center_x, center_y = 2, 2.3

    # Background circle
    bg_circle = Circle((2, 2), 1.5, facecolor='#f5f5f5',
                      edgecolor=primary_color, linewidth=4, alpha=1.0)
    ax.add_patch(bg_circle)

    # Robot head
    head = FancyBboxPatch((center_x - 0.6, center_y - 0.5), 1.2, 1.0,
                          boxstyle="round,pad=0.15",
                          facecolor=primary_color, edgecolor='white',
                          linewidth=3, alpha=0.95)
    ax.add_patch(head)

    # Eyes
    left_eye = Circle((center_x - 0.3, center_y + 0.15), 0.15,
                     facecolor=accent_color, edgecolor='white', linewidth=2.5)
    right_eye = Circle((center_x + 0.3, center_y + 0.15), 0.15,
                      facecolor=accent_color, edgecolor='white', linewidth=2.5)
    ax.add_patch(left_eye)
    ax.add_patch(right_eye)

    # Antenna
    ax.plot([center_x, center_x], [center_y + 0.5, center_y + 0.9],
           color=primary_color, linewidth=4)
    antenna_tip = Circle((center_x, center_y + 0.9), 0.1,
                        facecolor=secondary_color, edgecolor='white', linewidth=2.5)
    ax.add_patch(antenna_tip)

    # Smile
    smile = Arc((center_x, center_y - 0.15), 0.6, 0.4, angle=0,
               theta1=200, theta2=340, color='white', linewidth=3.5)
    ax.add_patch(smile)

    # Culture dish
    dish_y = center_y - 1.3
    dish = Circle((center_x, dish_y), 0.55, facecolor='white',
                 edgecolor=secondary_color, linewidth=3.5, alpha=0.95)
    ax.add_patch(dish)

    # Colonies
    colony_positions = [(center_x - 0.2, dish_y + 0.15),
                       (center_x + 0.25, dish_y),
                       (center_x - 0.15, dish_y - 0.2),
                       (center_x + 0.2, dish_y + 0.2)]
    for i, pos in enumerate(colony_positions):
        col = [accent_color, secondary_color, primary_color, accent_color][i]
        colony = Circle(pos, 0.1, facecolor=col, alpha=0.8, edgecolor='white', linewidth=1)
        ax.add_patch(colony)

    plt.tight_layout()
    plt.savefig(output_dir / 'culturebotai_icon.png',
                dpi=300, bbox_inches='tight', facecolor='white', pad_inches=0.1)
    plt.close()

    # Favicon
    fig, ax = plt.subplots(figsize=(2.56, 2.56), facecolor='white')
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 4)
    ax.axis('off')

    center_x, center_y = 2, 2.2

    # Simple robot head
    head = FancyBboxPatch((center_x - 0.7, center_y - 0.6), 1.4, 1.2,
                          boxstyle="round,pad=0.15",
                          facecolor=primary_color, edgecolor='white',
                          linewidth=4, alpha=1.0)
    ax.add_patch(head)

    # Eyes
    left_eye = Circle((center_x - 0.35, center_y + 0.2), 0.18,
                     facecolor=accent_color, edgecolor='white', linewidth=2.5)
    right_eye = Circle((center_x + 0.35, center_y + 0.2), 0.18,
                      facecolor=accent_color, edgecolor='white', linewidth=2.5)
    ax.add_patch(left_eye)
    ax.add_patch(right_eye)

    # Smile
    smile = Arc((center_x, center_y - 0.2), 0.7, 0.5, angle=0,
               theta1=200, theta2=340, color='white', linewidth=4)
    ax.add_patch(smile)

    # Small dish
    dish = Circle((center_x, 1.0), 0.4, facecolor='white',
                 edgecolor=secondary_color, linewidth=3, alpha=1.0)
    ax.add_patch(dish)

    plt.tight_layout()
    plt.savefig(output_dir / 'culturebotai_favicon.png',
                dpi=100, bbox_inches='tight', facecolor='white', pad_inches=0)
    plt.close()

    print("✓ CultureBotAI logos created")


def create_banner_logos(output_dir: PathLib):
    """Create horizontal banner versions."""
    from matplotlib import image

    # MicroGrowAgents banner
    fig, ax = plt.subplots(figsize=(16, 3), facecolor='white')
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 3)
    ax.axis('off')

    primary_color = '#1976d2'
    secondary_color = '#388e3c'

    # Load and place the icon
    icon_img = image.imread(output_dir / 'microgrowagents_icon.png')
    ax.imshow(icon_img, extent=[0, 3, 0, 3], aspect='auto', zorder=10)

    # Text
    ax.text(3.5, 1.5, 'MicroGrowAgents', fontsize=52, fontweight='bold',
           color=primary_color, va='center', family='sans-serif')
    ax.text(11.5, 1.5, 'AI-Powered Media Design', fontsize=20,
           color='#666666', va='center', family='sans-serif', style='italic')

    plt.tight_layout()
    plt.savefig(output_dir / 'microgrowagents_banner.png',
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

    # CultureBotAI banner
    fig, ax = plt.subplots(figsize=(16, 3), facecolor='white')
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 3)
    ax.axis('off')

    primary_color = '#0277bd'
    secondary_color = '#00acc1'
    accent_color = '#ffa726'

    # Robot icon on left
    center_x, center_y = 1.5, 1.8
    head = FancyBboxPatch((center_x - 0.6, center_y - 0.5), 1.2, 1.0,
                          boxstyle="round,pad=0.15",
                          facecolor=primary_color, edgecolor='white',
                          linewidth=3, alpha=0.95)
    ax.add_patch(head)

    # Eyes
    left_eye = Circle((center_x - 0.3, center_y + 0.15), 0.15,
                     facecolor=accent_color, edgecolor='white', linewidth=2)
    right_eye = Circle((center_x + 0.3, center_y + 0.15), 0.15,
                      facecolor=accent_color, edgecolor='white', linewidth=2)
    ax.add_patch(left_eye)
    ax.add_patch(right_eye)

    # Culture dish
    dish = Circle((center_x, 0.6), 0.45, facecolor='white',
                 edgecolor=secondary_color, linewidth=3, alpha=0.95)
    ax.add_patch(dish)

    # Text
    ax.text(3.5, 1.5, 'CultureBotAI', fontsize=52, fontweight='bold',
           color=primary_color, va='center', family='sans-serif')
    ax.text(11.0, 1.5, 'Automated Culture Intelligence', fontsize=20,
           color='#666666', va='center', family='sans-serif', style='italic')

    plt.tight_layout()
    plt.savefig(output_dir / 'culturebotai_banner.png',
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()

    print("✓ Banner logos created")


def create_readme(output_dir: PathLib):
    """Create README for logos directory."""
    readme_content = """# Project Logos

This directory contains logo graphics for MicroGrowAgents and CultureBotAI.

## MicroGrowAgents

AI-powered framework for microbial growth media design.

**Available formats:**
- `microgrowagents_logo_full.png` - Full logo with text (3600x1200px)
- `microgrowagents_icon.png` - Square icon (1200x1200px)
- `microgrowagents_favicon.png` - Small icon for favicons (256x256px)
- `microgrowagents_banner.png` - Horizontal banner (4800x900px)

**Design elements:**
- Stylized bacterial cell with flagella
- DNA helix motif
- AI network nodes
- Color scheme: Blues (#1976d2), Greens (#388e3c), Purple (#7b1fa2)

## CultureBotAI

Automated microbial culture intelligence platform.

**Available formats:**
- `culturebotai_logo_full.png` - Full logo with text (3600x1200px)
- `culturebotai_icon.png` - Square icon (1200x1200px)
- `culturebotai_favicon.png` - Small icon for favicons (256x256px)
- `culturebotai_banner.png` - Horizontal banner (4800x900px)

**Design elements:**
- Friendly robot character
- Culture dish with colonies
- AI connectivity motifs
- Color scheme: Deep Blue (#0277bd), Teal (#00acc1), Orange (#ffa726)

## Usage Guidelines

### Web & Documentation
- Use full logos for headers and main branding
- Use icons for social media avatars and small spaces
- Use favicons for browser tabs and bookmarks
- Use banners for GitHub repository headers

### Print
All logos are provided at 300 DPI for high-quality printing.

### Colors
Logos use consistent color schemes optimized for:
- Digital displays (RGB)
- Professional/scientific contexts
- Accessibility (sufficient contrast)

## Regeneration

To regenerate logos, run:
```bash
uv run python scripts/generate_project_logos.py
```

## License

These logos are part of the MicroGrowAgents project. See LICENSE for details.
"""

    with open(output_dir / 'README.md', 'w') as f:
        f.write(readme_content)

    print("✓ README.md created")


def main():
    """Main execution function."""
    # Define output directory
    base_dir = PathLib(__file__).parent.parent
    output_dir = base_dir / "docs" / "logos"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("GENERATING PROJECT LOGOS")
    print("=" * 80)
    print(f"\nOutput directory: {output_dir}\n")

    # Generate logos
    create_microgrow_agents_logo(output_dir)
    create_culturebot_ai_logo(output_dir)
    create_banner_logos(output_dir)
    create_readme(output_dir)

    print("\n" + "=" * 80)
    print("COMPLETE! Generated files:")
    print("=" * 80)

    logo_files = sorted(output_dir.glob("*.png"))
    for logo_file in logo_files:
        size_kb = logo_file.stat().st_size / 1024
        print(f"  - {logo_file.name} ({size_kb:.1f} KB)")
    print("  - README.md")

    print("\n" + "=" * 80)


if __name__ == "__main__":
    main()
