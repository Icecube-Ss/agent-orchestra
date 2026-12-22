"""Build a self-contained Python archive from a fixed file list, including the license."""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import portable


def build(destination):
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for source, target in (
            ("portable.py", "__main__.py"),
            ("runtime/card-editor/orchestra_core.py", "orchestra_core.py"),
            ("docs/" + portable.PAGE, portable.PAGE),
            ("LICENSE", "LICENSE"),
        ):
            content = (ROOT/source).read_text(encoding="utf8")
            if target == portable.PAGE and content != portable.html(portable.report(
                    portable.normalize(portable.example()), True)):
                raise ValueError("Update the bundled example first")
            archive.writestr(target, content.encode("utf8"))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
