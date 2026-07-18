"""
find_rclone.py - Tim duong dan rclone.exe tren Windows
=======================================================

Tim rclone theo thu tu uu tien:
  1. Cung thu muc voi script (de nhat)
  2. Thu muc project root
  3. WinGet packages (winget install Rclone.Rclone)
  4. PATH he thong (neu da them tay)
"""

import os
import shutil
import subprocess
from pathlib import Path


def find_rclone() -> str | None:
    """
    Tim duong dan rclone.exe.
    Tra ve duong dan day du neu tim thay, None neu khong tim thay.
    """
    # 1. Tim trong PATH truoc (nhanh nhat)
    rclone_in_path = shutil.which("rclone")
    if rclone_in_path:
        return rclone_in_path

    # 2. Tim canh script nay
    script_dir = Path(__file__).resolve().parent
    candidate = script_dir / "rclone.exe"
    if candidate.exists():
        return str(candidate)

    # 3. Tim o thu muc project root
    project_root = script_dir.parent
    candidate = project_root / "rclone.exe"
    if candidate.exists():
        return str(candidate)

    # 4. Tim trong WinGet packages
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        winget_base = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
        if winget_base.exists():
            # Tim tat ca thu muc co ten bat dau bang Rclone
            for pkg_dir in winget_base.glob("Rclone.Rclone*"):
                # Tim rclone.exe ben trong
                for exe in pkg_dir.rglob("rclone.exe"):
                    return str(exe)

    # 5. Tim o Program Files
    for prog_dir in [
        Path(os.environ.get("ProgramFiles", "C:/Program Files")),
        Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")),
    ]:
        candidate = prog_dir / "rclone" / "rclone.exe"
        if candidate.exists():
            return str(candidate)

    return None


def get_rclone_or_exit() -> str:
    """
    Tim rclone, neu khong thay thi in huong dan va thoat.
    """
    rclone = find_rclone()

    if rclone:
        try:
            result = subprocess.run(
                [rclone, "version"],
                capture_output=True, text=True, check=True
            )
            version_line = result.stdout.strip().split("\n")[0]
            print(f"[rclone] Tim thay: {rclone}")
            print(f"[rclone] Phien ban: {version_line}")
            return rclone
        except Exception as e:
            print(f"[error] rclone gap loi: {e}")

    # Khong tim thay → in huong dan
    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent
    print("[error] Khong tim thay rclone!")
    print()
    print("Cach 1 (Don gian nhat):")
    print(f"  1. Tai rclone.exe tai: https://rclone.org/downloads/")
    print(f"     -> Windows -> rclone-vX.XX-windows-amd64.zip")
    print(f"  2. Giai nen, copy file rclone.exe vao:")
    print(f"     {project_root}\\")
    print()
    print("Cach 2 (Cai vao he thong):")
    print("  winget install Rclone.Rclone")
    print("  -> Sau do mo terminal moi va chay lai script.")

    import sys
    sys.exit(1)
