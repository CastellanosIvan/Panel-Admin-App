from pathlib import Path
import shutil

files = [
    Path("frontend/src/App.jsx"),
    Path("frontend/src/SeriesModule.jsx")
]

for file in files:
    if not file.exists():
        continue

    backup = file.with_name(file.name + ".backup_utf8")
    shutil.copy2(file, backup)

    text = file.read_text(encoding="utf-8")

    for _ in range(3):
        if not any(x in text for x in ("Ã", "Â", "â€", "ð")):
            break
        try:
            fixed = text.encode("cp1252").decode("utf-8")
            if fixed == text:
                break
            text = fixed
        except (UnicodeEncodeError, UnicodeDecodeError):
            break

    file.write_text(text, encoding="utf-8")
    print(f"Revisado: {file}")

print("Proceso terminado. Se conservaron respaldos.")
