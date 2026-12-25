#!/usr/bin/env python3
"""
Generate CultureBotAI Multi-Scale logos showing liquid culture across different scales.

Represents:
- High-throughput 96-well plates
- Test tubes and flasks
- Bioreactors
- Robotic liquid handlers
"""

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, FancyBboxPatch, Arc, Ellipse, Polygon
import numpy as np
from pathlib import Path as PathLib


def draw_robot_head(ax, center_x, center_y, scale=1.0):
    """Draw the robot head (reusable across all versions)."""
    primary_color = '#0277bd'  # Deep blue
    accent_color = '#ffa726'  # Orange accent
    secondary_color = '#00acc1'  # Teal

    # Head (rounded rectangle)
    head = FancyBboxPatch((center_x - 0.6*scale, center_y - 0.5*scale),
                          1.2*scale, 1.0*scale,
                          boxstyle="round,pad=0.15",
                          facecolor=primary_color, edgecolor='white',
                          linewidth=3*scale, alpha=0.95)
    ax.add_patch(head)

    # Eyes
    left_eye = Circle((center_x - 0.3*scale, center_y + 0.15*scale), 0.15*scale,
                     facecolor=accent_color, edgecolor='white', linewidth=2.5*scale)
    right_eye = Circle((center_x + 0.3*scale, center_y + 0.15*scale), 0.15*scale,
                      facecolor=accent_color, edgecolor='white', linewidth=2.5*scale)
    ax.add_patch(left_eye)
    ax.add_patch(right_eye)

    # Antenna
    ax.plot([center_x, center_x], [center_y + 0.5*scale, center_y + 0.9*scale],
           color=primary_color, linewidth=4*scale)
    antenna_tip = Circle((center_x, center_y + 0.9*scale), 0.1*scale,
                        facecolor=secondary_color, edgecolor='white', linewidth=2.5*scale)
    ax.add_patch(antenna_tip)

    # Smile
    smile = Arc((center_x, center_y - 0.15*scale), 0.6*scale, 0.4*scale, angle=0,
               theta1=200, theta2=340, color='white', linewidth=3.5*scale)
    ax.add_patch(smile)


def draw_96well_plate(ax, center_x, center_y, scale=1.0, color='#00acc1'):
    """Draw a 96-well plate."""
    # Plate outline
    plate = Rectangle((center_x - 0.6*scale, center_y - 0.4*scale),
                     1.2*scale, 0.8*scale,
                     facecolor='white', edgecolor=color, linewidth=2.5*scale)
    ax.add_patch(plate)

    # Draw grid of wells (8x12)
    well_size = 0.06*scale
    spacing_x = 0.11*scale
    spacing_y = 0.09*scale
    start_x = center_x - 0.55*scale
    start_y = center_y - 0.35*scale

    for row in range(8):
        for col in range(12):
            x = start_x + col * spacing_x
            y = start_y + row * spacing_y
            well = Circle((x, y), well_size, facecolor=color, alpha=0.6)
            ax.add_patch(well)


def draw_test_tubes(ax, center_x, center_y, scale=1.0, color='#0277bd'):
    """Draw test tubes with liquid."""
    tube_width = 0.15*scale
    tube_height = 0.6*scale

    for i, x_off in enumerate([-0.4, -0.15, 0.1, 0.35]):
        x = center_x + x_off*scale
        y = center_y - 0.3*scale

        # Tube body
        tube = Rectangle((x - tube_width/2, y), tube_width, tube_height,
                        facecolor='white', edgecolor=color, linewidth=2*scale, alpha=0.9)
        ax.add_patch(tube)

        # Liquid level (varies)
        liquid_height = tube_height * (0.4 + i*0.15)
        liquid = Rectangle((x - tube_width/2, y), tube_width, liquid_height,
                          facecolor=color, alpha=0.5)
        ax.add_patch(liquid)

        # Cap
        cap = Ellipse((x, y + tube_height), tube_width*1.2, 0.08*scale,
                     facecolor=color, edgecolor=color, alpha=0.8)
        ax.add_patch(cap)


def draw_flask(ax, center_x, center_y, scale=1.0, color='#00acc1'):
    """Draw an Erlenmeyer flask."""
    # Flask body (triangle shape)
    base_width = 0.6*scale
    neck_width = 0.15*scale

    # Bottom part (conical)
    points = [
        [center_x - base_width/2, center_y - 0.35*scale],  # bottom left
        [center_x + base_width/2, center_y - 0.35*scale],  # bottom right
        [center_x + neck_width/2, center_y + 0.15*scale],  # top right
        [center_x - neck_width/2, center_y + 0.15*scale],  # top left
    ]
    flask_body = Polygon(points, facecolor='white', edgecolor=color,
                        linewidth=2.5*scale, alpha=0.9)
    ax.add_patch(flask_body)

    # Liquid in flask
    liquid_points = [
        [center_x - base_width/2, center_y - 0.35*scale],
        [center_x + base_width/2, center_y - 0.35*scale],
        [center_x + 0.25*scale, center_y - 0.05*scale],
        [center_x - 0.25*scale, center_y - 0.05*scale],
    ]
    liquid = Polygon(liquid_points, facecolor=color, alpha=0.5)
    ax.add_patch(liquid)

    # Neck
    neck = Rectangle((center_x - neck_width/2, center_y + 0.15*scale),
                    neck_width, 0.25*scale,
                    facecolor='white', edgecolor=color, linewidth=2.5*scale)
    ax.add_patch(neck)

    # Opening
    opening = Ellipse((center_x, center_y + 0.4*scale), neck_width*1.3, 0.06*scale,
                     facecolor=color, alpha=0.8)
    ax.add_patch(opening)


def draw_bioreactor(ax, center_x, center_y, scale=1.0, color='#0277bd'):
    """Draw a bioreactor vessel."""
    # Main vessel (cylinder)
    width = 0.5*scale
    height = 0.8*scale

    # Vessel body
    vessel = FancyBboxPatch((center_x - width/2, center_y - 0.4*scale),
                           width, height,
                           boxstyle="round,pad=0.05",
                           facecolor='white', edgecolor=color,
                           linewidth=2.5*scale, alpha=0.9)
    ax.add_patch(vessel)

    # Liquid
    liquid = Rectangle((center_x - width/2, center_y - 0.4*scale),
                      width, height*0.7,
                      facecolor=color, alpha=0.5)
    ax.add_patch(liquid)

    # Impeller (stirrer)
    ax.plot([center_x, center_x], [center_y - 0.2*scale, center_y + 0.35*scale],
           color=color, linewidth=2*scale, alpha=0.8)
    # Impeller blades
    ax.plot([center_x - 0.15*scale, center_x + 0.15*scale],
           [center_y - 0.1*scale, center_y - 0.1*scale],
           color=color, linewidth=2*scale, alpha=0.8)

    # Ports/sensors
    for y_off in [0.2, 0.0, -0.2]:
        port = Circle((center_x + width/2 + 0.05*scale, center_y + y_off*scale),
                     0.04*scale, facecolor=color, alpha=0.8)
        ax.add_patch(port)

    # Top cap
    cap = Ellipse((center_x, center_y + 0.4*scale), width*1.1, 0.1*scale,
                 facecolor=color, edgecolor=color, alpha=0.8)
    ax.add_patch(cap)


def draw_pipette(ax, x, y, angle=0, scale=1.0, color='#666666'):
    """Draw a robotic pipette tip."""
    # Rotate coordinates
    cos_a = np.cos(np.radians(angle))
    sin_a = np.sin(np.radians(angle))

    # Pipette body
    length = 0.4*scale
    width = 0.08*scale

    points = [
        [x - width/2, y],
        [x + width/2, y],
        [x + width/3, y - length],
        [x - width/3, y - length],
    ]

    # Rotate points
    rotated = []
    for px, py in points:
        rx = x + (px - x) * cos_a - (py - y) * sin_a
        ry = y + (px - x) * sin_a + (py - y) * cos_a
        rotated.append([rx, ry])

    pipette = Polygon(rotated, facecolor=color, edgecolor='white',
                     linewidth=1.5*scale, alpha=0.8)
    ax.add_patch(pipette)

    # Tip
    tip_points = [
        [x - width/3, y - length],
        [x + width/3, y - length],
        [x, y - length - 0.15*scale],
    ]
    rotated_tip = []
    for px, py in tip_points:
        rx = x + (px - x) * cos_a - (py - y) * sin_a
        ry = y + (px - x) * sin_a + (py - y) * cos_a
        rotated_tip.append([rx, ry])

    tip = Polygon(rotated_tip, facecolor='#00acc1', alpha=0.6)
    ax.add_patch(tip)


def create_culturebotai_multi_logo_full(output_dir: PathLib):
    """Create full logo with multi-scale liquid culture."""
    fig, ax = plt.subplots(figsize=(12, 4), facecolor='white')
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 4)
    ax.axis('off')

    primary_color = '#0277bd'
    secondary_color = '#00acc1'

    # Robot head at top
    draw_robot_head(ax, 1.5, 2.8, scale=0.7)

    # Multi-scale vessels below (left to right: 96-well, tubes, flask, bioreactor)
    draw_96well_plate(ax, 0.6, 1.2, scale=0.5, color=secondary_color)
    draw_test_tubes(ax, 1.5, 1.2, scale=0.35, color=primary_color)
    draw_flask(ax, 2.2, 1.2, scale=0.4, color=secondary_color)
    draw_bioreactor(ax, 2.8, 1.2, scale=0.45, color=primary_color)

    # Pipette tips coming from robot
    draw_pipette(ax, 1.2, 2.2, angle=-30, scale=0.5)
    draw_pipette(ax, 1.8, 2.2, angle=-15, scale=0.5)

    # Text
    ax.text(4.0, 2.5, 'CultureBot', fontsize=48, fontweight='bold',
           color=primary_color, va='center', family='sans-serif')
    ax.text(4.0, 1.5, 'AI', fontsize=48, fontweight='bold',
           color=secondary_color, va='center', family='sans-serif')

    # Tagline
    ax.text(6.5, 0.5, 'Multi-Scale Liquid Culture Automation', fontsize=14,
           color='#666666', va='center', family='sans-serif', style='italic')

    plt.tight_layout()
    plt.savefig(output_dir / 'culturebotai_multi_logo_full.png',
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    print("✓ CultureBotAI Multi full logo created")


def create_culturebotai_multi_icon(output_dir: PathLib):
    """Create square icon with multi-scale representation."""
    fig, ax = plt.subplots(figsize=(4, 4), facecolor='white')
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 4)
    ax.axis('off')

    primary_color = '#0277bd'
    secondary_color = '#00acc1'

    # Background circle
    bg_circle = Circle((2, 2), 1.5, facecolor='#f5f5f5',
                      edgecolor=primary_color, linewidth=4, alpha=1.0)
    ax.add_patch(bg_circle)

    # Robot head at top
    draw_robot_head(ax, 2, 2.6, scale=0.6)

    # Multi-scale vessels in a row
    draw_96well_plate(ax, 1.2, 1.3, scale=0.35, color=secondary_color)
    draw_flask(ax, 2.0, 1.3, scale=0.35, color=primary_color)
    draw_bioreactor(ax, 2.8, 1.3, scale=0.35, color=secondary_color)

    # Pipette
    draw_pipette(ax, 1.8, 2.2, angle=-20, scale=0.4)

    plt.tight_layout()
    plt.savefig(output_dir / 'culturebotai_multi_icon.png',
                dpi=300, bbox_inches='tight', facecolor='white', pad_inches=0.1)
    plt.close()
    print("✓ CultureBotAI Multi icon created")


def create_culturebotai_multi_banner(output_dir: PathLib):
    """Create horizontal banner."""
    fig, ax = plt.subplots(figsize=(16, 3), facecolor='white')
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 3)
    ax.axis('off')

    primary_color = '#0277bd'
    secondary_color = '#00acc1'

    # Robot head
    draw_robot_head(ax, 1.0, 1.8, scale=0.6)

    # Multi-scale vessels
    draw_96well_plate(ax, 2.0, 1.0, scale=0.4, color=secondary_color)
    draw_flask(ax, 2.7, 1.0, scale=0.4, color=primary_color)
    draw_bioreactor(ax, 3.4, 1.0, scale=0.4, color=secondary_color)

    # Pipettes
    draw_pipette(ax, 0.8, 1.5, angle=-25, scale=0.4)
    draw_pipette(ax, 1.2, 1.5, angle=-15, scale=0.4)

    # Text
    ax.text(4.5, 1.5, 'CultureBotAI', fontsize=52, fontweight='bold',
           color=primary_color, va='center', family='sans-serif')
    ax.text(11.0, 1.5, 'Multi-Scale Liquid Culture', fontsize=20,
           color='#666666', va='center', family='sans-serif', style='italic')

    plt.tight_layout()
    plt.savefig(output_dir / 'culturebotai_multi_banner.png',
                dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    print("✓ CultureBotAI Multi banner created")


def create_culturebotai_multi_favicon(output_dir: PathLib):
    """Create favicon by resizing the icon."""
    from PIL import Image
    icon_path = output_dir / 'culturebotai_multi_icon.png'

    if icon_path.exists():
        icon_image = Image.open(icon_path)
        favicon = icon_image.resize((256, 256), Image.Resampling.LANCZOS)
        favicon.save(output_dir / 'culturebotai_multi_favicon.png')
        print("✓ CultureBotAI Multi favicon created")


def main():
    """Main execution function."""
    base_dir = PathLib(__file__).parent.parent
    output_dir = base_dir / "docs" / "logos"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("GENERATING CULTUREBOTAI MULTI-SCALE LOGOS")
    print("=" * 80)
    print(f"\nOutput directory: {output_dir}\n")

    # Generate logos
    create_culturebotai_multi_icon(output_dir)
    create_culturebotai_multi_logo_full(output_dir)
    create_culturebotai_multi_banner(output_dir)
    create_culturebotai_multi_favicon(output_dir)

    print("\n" + "=" * 80)
    print("COMPLETE! Generated files:")
    print("=" * 80)

    for filename in ['culturebotai_multi_logo_full.png',
                     'culturebotai_multi_icon.png',
                     'culturebotai_multi_banner.png',
                     'culturebotai_multi_favicon.png']:
        filepath = output_dir / filename
        if filepath.exists():
            size_kb = filepath.stat().st_size / 1024
            print(f"  - {filename} ({size_kb:.1f} KB)")

    print("\n" + "=" * 80)


if __name__ == "__main__":
    main()
