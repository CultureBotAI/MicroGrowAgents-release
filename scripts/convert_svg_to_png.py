#!/usr/bin/env python3
"""Convert SVG files to PNG for preview."""

from pathlib import Path
import subprocess

def convert_svg_to_png(svg_path: Path, png_path: Path, dpi: int = 150):
    """Convert SVG to PNG using cairosvg or rsvg-convert."""
    try:
        # Try cairosvg first
        import cairosvg
        cairosvg.svg2png(url=str(svg_path), write_to=str(png_path), dpi=dpi)
        print(f"✓ Converted {svg_path.name} → {png_path.name} (cairosvg)")
        return True
    except ImportError:
        pass

    # Try rsvg-convert (part of librsvg, often pre-installed on macOS)
    try:
        subprocess.run([
            'rsvg-convert',
            '-d', str(dpi),
            '-p', str(dpi),
            svg_path,
            '-o', png_path
        ], check=True, capture_output=True)
        print(f"✓ Converted {svg_path.name} → {png_path.name} (rsvg-convert)")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass

    # Try qlmanage (macOS Quick Look)
    try:
        subprocess.run([
            'qlmanage',
            '-t',
            '-s', '1650',  # width in pixels for 11" at 150 DPI
            '-o', png_path.parent,
            svg_path
        ], check=True, capture_output=True)

        # qlmanage creates a file with .png appended
        temp_file = svg_path.parent / f"{svg_path.name}.png"
        if temp_file.exists():
            temp_file.rename(png_path)
            print(f"✓ Converted {svg_path.name} → {png_path.name} (qlmanage)")
            return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass

    print(f"✗ Could not convert {svg_path.name} - no converter available")
    return False


def main():
    base_dir = Path(__file__).parent.parent
    arch_dir = base_dir / "docs" / "architecture"

    svg_files = [
        'microgrow_agents_architecture_simplified.svg',
        'microgrow_agents_workflows_simplified.svg'
    ]

    print("Converting simplified SVG diagrams to PNG...\n")

    for svg_file in svg_files:
        svg_path = arch_dir / svg_file
        png_path = arch_dir / svg_file.replace('.svg', '.png')

        if svg_path.exists():
            convert_svg_to_png(svg_path, png_path, dpi=150)
        else:
            print(f"✗ {svg_file} not found")

    print("\nDone!")


if __name__ == "__main__":
    main()
