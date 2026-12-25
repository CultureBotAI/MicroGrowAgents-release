#!/usr/bin/env python3
"""Upload MicroGrowAgents (MGA) data to Google Drive shared folder.

Creates a standardized folder structure and uploads tarballed data directories.
Updates download.yaml with the resulting file IDs.

Usage:
    uv run python scripts/upload_to_gdrive.py --parent-folder-id FOLDER --shared-drive-id DRIVE
"""

import argparse
import json
import tarfile
import tempfile
from pathlib import Path
from typing import Any, Optional

SA_KEY = Path.home() / (
    "Documents/VIMSS/ontology/KG-Hub/KG-Microbe/"
    "CultureBotHT/CultureBotHT/credentials/service_account.json"
)
REPO_ROOT = Path(__file__).parent.parent


def get_drive_service():
    """Authenticate and return Drive API service."""
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_file(
        str(SA_KEY), scopes=["https://www.googleapis.com/auth/drive"]
    )
    return build("drive", "v3", credentials=creds)


def validate_parent_folder(drive: Any, parent_id: str, shared_drive_id: str) -> None:
    """Reject a missing, inaccessible, or incorrectly scoped upload parent before writes."""
    parent = drive.files().get(
        fileId=parent_id,
        fields="id,mimeType,driveId,trashed,capabilities(canAddChildren)",
        supportsAllDrives=True,
    ).execute()
    if parent.get("id") != parent_id:
        raise ValueError("Upload parent metadata does not match the requested folder ID.")
    if parent.get("mimeType") != "application/vnd.google-apps.folder":
        raise ValueError("Upload parent must be a Google Drive folder.")
    if parent.get("trashed") is not False:
        raise ValueError("Upload parent is trashed or its status is unavailable.")
    if parent.get("driveId") != shared_drive_id:
        raise ValueError("Upload parent must belong to the requested shared drive.")
    if not parent.get("capabilities", {}).get("canAddChildren", False):
        raise PermissionError("Upload parent does not permit adding files or folders.")


def _nonempty_id(value: str) -> str:
    identifier = value.strip()
    if not identifier:
        raise argparse.ArgumentTypeError("a nonempty Drive ID is required")
    return identifier


def create_folder(drive, name: str, parent_id: str) -> str:
    """Create a folder on Google Drive. Returns folder ID."""
    # Check if folder already exists
    results = drive.files().list(
        q=f"'{parent_id}' in parents and name='{name}' and mimeType='application/vnd.google-apps.folder' and trashed=false",
        fields="files(id, name)",
        supportsAllDrives=True,
        includeItemsFromAllDrives=True,
    ).execute()

    existing = results.get("files", [])
    if existing:
        print(f"    Folder '{name}' already exists: {existing[0]['id']}")
        return existing[0]["id"]

    metadata = {
        "name": name,
        "mimeType": "application/vnd.google-apps.folder",
        "parents": [parent_id],
    }
    folder = drive.files().create(
        body=metadata,
        fields="id",
        supportsAllDrives=True,
    ).execute()
    print(f"    Created folder '{name}': {folder['id']}")
    return folder["id"]


def upload_file(drive, local_path: Path, parent_id: str, name: Optional[str] = None) -> str:
    """Upload a file to Google Drive. Returns file ID."""
    fname = name or local_path.name

    # Check if file already exists
    results = drive.files().list(
        q=f"'{parent_id}' in parents and name='{fname}' and trashed=false",
        fields="files(id, name, size)",
        supportsAllDrives=True,
        includeItemsFromAllDrives=True,
    ).execute()

    existing = results.get("files", [])
    if existing:
        print(f"    File '{fname}' already exists: {existing[0]['id']} — skipping")
        return existing[0]["id"]

    from googleapiclient.http import MediaFileUpload

    metadata = {"name": fname, "parents": [parent_id]}
    media = MediaFileUpload(str(local_path), resumable=True)
    request = drive.files().create(
        body=metadata,
        media_body=media,
        fields="id, size",
        supportsAllDrives=True,
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            print(f"    Uploading {fname}: {pct}%", end="\r")

    size_mb = int(response.get("size", 0)) / 1024 / 1024
    print(f"    Uploaded {fname}: {response['id']} ({size_mb:.1f} MB)")
    return response["id"]


def tar_directory(src_dir: Path, tar_path: Path) -> Path:
    """Create a tar.gz of a directory."""
    print(f"    Tarring {src_dir.name}...")
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add(str(src_dir), arcname=src_dir.name)
    size_mb = tar_path.stat().st_size / 1024 / 1024
    print(f"    Created {tar_path.name} ({size_mb:.1f} MB)")
    return tar_path


def main(argv: Optional[list[str]] = None) -> dict[str, str]:
    """Upload MGA data beneath an explicitly selected and validated shared-drive parent."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent-folder-id", required=True, type=_nonempty_id,
                        help="Existing folder to contain the MGA-data directory")
    parser.add_argument("--shared-drive-id", required=True, type=_nonempty_id,
                        help="Intended shared drive; the parent must belong to this drive")
    args = parser.parse_args(argv)
    print("=" * 60)
    print("MGA Data Upload to Google Drive")
    print("=" * 60)

    drive = get_drive_service()
    validate_parent_folder(drive, args.parent_folder_id, args.shared_drive_id)

    # Create MGA-data subfolder structure
    print("\n1. Creating folder structure...")
    mga_folder_id = create_folder(drive, "MGA-data", args.parent_folder_id)

    subfolder_ids = {}
    for name in ["raw", "experimental", "pdfs", "designs", "models", "bakta_annotations"]:
        subfolder_ids[name] = create_folder(drive, name, mga_folder_id)

    uploaded_ids = {}

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        # 2. Upload raw data files (individual files, not tarred)
        print("\n2. Uploading raw data files...")
        raw_files = [
            ("data/raw/mp_medium_ingredient_properties.csv", "mp_medium_ingredient_properties.csv"),
            ("data/raw/compound_mappings_strict_final.tsv", "compound_mappings_strict_final.tsv"),
        ]
        for rel_path, name in raw_files:
            local = REPO_ROOT / rel_path
            if local.exists():
                fid = upload_file(drive, local, subfolder_ids["raw"], name)
                uploaded_ids[f"raw/{name}"] = fid

        # 3. Upload experimental data (tar.gz)
        print("\n3. Uploading experimental data...")
        exp_dir = REPO_ROOT / "data" / "experimental"
        if exp_dir.exists():
            tar_path = tar_directory(exp_dir, tmp / "experimental.tar.gz")
            fid = upload_file(drive, tar_path, subfolder_ids["experimental"])
            uploaded_ids["experimental/experimental.tar.gz"] = fid

        # 4. Upload PDFs (tar.gz)
        print("\n4. Uploading PDFs...")
        pdfs_dir = REPO_ROOT / "data" / "pdfs"
        if pdfs_dir.exists():
            tar_path = tar_directory(pdfs_dir, tmp / "pdfs.tar.gz")
            fid = upload_file(drive, tar_path, subfolder_ids["pdfs"])
            uploaded_ids["pdfs/pdfs.tar.gz"] = fid

        # 5. Upload designs (tar.gz)
        print("\n5. Uploading designs...")
        designs_dir = REPO_ROOT / "data" / "designs"
        if designs_dir.exists():
            tar_path = tar_directory(designs_dir, tmp / "designs.tar.gz")
            fid = upload_file(drive, tar_path, subfolder_ids["designs"])
            uploaded_ids["designs/designs.tar.gz"] = fid

        # 6. Upload SBML models (tar.gz)
        print("\n6. Uploading SBML models...")
        models_dir = REPO_ROOT / "data" / "processed" / "models"
        if models_dir.exists():
            tar_path = tar_directory(models_dir, tmp / "models.tar.gz")
            fid = upload_file(drive, tar_path, subfolder_ids["models"])
            uploaded_ids["models/models.tar.gz"] = fid

    # Summary
    print("\n" + "=" * 60)
    print("Upload Summary")
    print("=" * 60)
    for name, fid in uploaded_ids.items():
        print(f"  {name:50s} → {fid}")

    # Save file IDs for download.yaml update
    ids_path = REPO_ROOT / "outputs" / "recommendations" / "gdrive_file_ids.json"
    ids_path.parent.mkdir(parents=True, exist_ok=True)
    with open(ids_path, "w") as f:
        json.dump(uploaded_ids, f, indent=2)
    print(f"\nFile IDs saved to: {ids_path}")

    return uploaded_ids


if __name__ == "__main__":
    uploaded = main()
