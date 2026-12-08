from pathlib import Path
import shutil

files = [
    Path("frontend/src/App.jsx"),
    Path("frontend/src/SeriesModule.jsx"),
]

cp1252 = "cp1252"

for path in files:
    if not path.exists():
        continue

    backup = path.with_name(path.name + ".backup_lineas")
    shutil.copy2(path, backup)

    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    repaired = []

    for line in lines:
        for _ in range(3):
            try:
                candidate = line.encode(cp1252, errors="strict").decode("utf-8", errors="strict")
                if candidate == line:
                    break
                line = candidate
            except (UnicodeEncodeError, UnicodeDecodeError):
                break
        repaired.append(line)

    path.write_text("".join(repaired), encoding="utf-8")
    print(f"Revisado: {path}")

print("Reparación por líneas terminada.")
