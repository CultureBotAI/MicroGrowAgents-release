#!/usr/bin/env python
"""
Test CarveMe Docker integration.

Verifies that CarveMe can be accessed via Docker and the wrapper works.

Usage:
    uv run python scripts/test_carveme_docker.py
"""

import subprocess


def test_docker_available():
    """Test that Docker is running."""
    print("=== Test 1: Docker Availability ===")
    try:
        result = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            print("✓ Docker is running")
            return True
        else:
            print("❌ Docker daemon not running")
            return False
    except Exception as e:
        print(f"❌ Docker not available: {e}")
        return False


def test_carveme_image():
    """Test that CarveMe Docker image is available."""
    print("\n=== Test 2: CarveMe Docker Image ===")
    try:
        result = subprocess.run(
            ["docker", "images", "wangxiugong/carveme", "--format", "{{.Repository}}:{{.Tag}}"],
            capture_output=True,
            text=True,
            timeout=10
        )
        if "wangxiugong/carveme" in result.stdout:
            print(f"✓ CarveMe image available: {result.stdout.strip()}")
            return True
        else:
            print("❌ CarveMe image not found")
            print("   Run: docker pull wangxiugong/carveme:latest")
            return False
    except Exception as e:
        print(f"❌ Error checking image: {e}")
        return False


def test_carveme_command():
    """Test that CarveMe command works in Docker."""
    print("\n=== Test 3: CarveMe Command ===")
    try:
        result = subprocess.run(
            ["docker", "run", "--rm", "wangxiugong/carveme:latest", "carve", "--help"],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0 and "Reconstruct a metabolic model" in result.stdout:
            print("✓ CarveMe command works")
            print(f"   Usage help: {len(result.stdout.split(chr(10)))} lines")
            return True
        else:
            print(f"❌ CarveMe command failed: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ Error running CarveMe: {e}")
        return False


def test_docker_wrapper():
    """Test Python Docker wrapper."""
    print("\n=== Test 4: Python Docker Wrapper ===")
    try:
        from microgrowagents.utils.docker_carveme import DockerCarveMe

        # Initialize wrapper with specific image
        wrapper = DockerCarveMe(docker_image="wangxiugong/carveme:latest")
        print("✓ DockerCarveMe initialized")
        print(f"   Image: {wrapper.docker_image}")

        # Test version retrieval
        version = wrapper.get_version()
        print(f"   Version: {version}")

        return True
    except Exception as e:
        print(f"❌ Wrapper initialization failed: {e}")
        return False


def test_platform_compatibility():
    """Check platform compatibility warning."""
    print("\n=== Test 5: Platform Compatibility ===")
    try:
        result = subprocess.run(
            ["docker", "run", "--rm", "wangxiugong/carveme:latest", "carve", "--help"],
            capture_output=True,
            text=True,
            timeout=30
        )

        if "platform" in result.stderr.lower():
            print("⚠️  Platform mismatch detected:")
            for line in result.stderr.split('\n'):
                if 'platform' in line.lower():
                    print(f"   {line}")
            print("   This is OK - Docker will emulate amd64 on arm64")
            print("   (May be slightly slower but functional)")
        else:
            print("✓ No platform issues")

        return True
    except Exception as e:
        print(f"❌ Error checking platform: {e}")
        return False


def main():
    """Run all tests."""
    print("=" * 70)
    print("CarveMe Docker Integration Tests")
    print("=" * 70)
    print()

    results = []
    results.append(("Docker Available", test_docker_available()))
    results.append(("CarveMe Image", test_carveme_image()))
    results.append(("CarveMe Command", test_carveme_command()))
    results.append(("Docker Wrapper", test_docker_wrapper()))
    results.append(("Platform Check", test_platform_compatibility()))

    print("\n" + "=" * 70)
    print("Test Summary")
    print("=" * 70)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✓ PASS" if result else "❌ FAIL"
        print(f"{status:8} - {name}")

    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n✅ CarveMe Docker integration is fully functional!")
        print("\nNext steps:")
        print("1. Extract genome FASTA for test organism")
        print("2. Run test reconstruction with: agent.reconstruct_model()")
        print("3. Validate model with FBA")
    else:
        print("\n⚠️  Some tests failed. Review output above.")

    print()


if __name__ == "__main__":
    main()
