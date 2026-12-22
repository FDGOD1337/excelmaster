"""Write the Windows version resource used by PyInstaller."""
from pathlib import Path

PRODUCT = "ExcelMaster"
DESCRIPTION = "Сверка прайсов по артикулу"
AUTHOR = "Илья Карпов"


def main():
    root = Path(__file__).resolve().parent
    version = (root / "VERSION").read_text(encoding="ascii").strip()
    parts = tuple(map(int, version.split("."))) + (0,)
    if len(parts) != 4 or not all(0 <= part <= 65535 for part in parts):
        raise ValueError("Expected three 16-bit version components")

    resource = f"""VSVersionInfo(
    ffi=FixedFileInfo(filevers={parts}, prodvers={parts}, mask=63, flags=0,
                      OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
    kids=[
        StringFileInfo([StringTable('040904B0', [
            StringStruct('CompanyName', '{AUTHOR}'),
            StringStruct('Author', '{AUTHOR}'),
            StringStruct('FileDescription', '{DESCRIPTION}'),
            StringStruct('FileVersion', '{version}'),
            StringStruct('InternalName', '{PRODUCT}'),
            StringStruct('LegalCopyright', '© 2026 {AUTHOR}'),
            StringStruct('OriginalFilename', '{PRODUCT}.exe'),
            StringStruct('ProductName', '{PRODUCT}'),
            StringStruct('ProductVersion', '{version}')
        ])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])
    ]
)
"""
    build = root / "build"
    build.mkdir(exist_ok=True)
    (build / "version.txt").write_text(resource, encoding="utf-8")


if __name__ == "__main__":
    main()
