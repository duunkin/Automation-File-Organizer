import os
import shutil

SANDBOX_DIR = os.path.abspath("test_downloads")

SAMPLE_FILES = [
    "invoice.pdf",
    "vacation.jpg",
    "clip.mp4",
    "notes.txt",
    "archive.zip",
    ".DS_Store",
    "duplicate.pdf",
]


def build_sandbox(target_dir: str = SANDBOX_DIR, reset: bool = True) -> None:
    if reset and os.path.exists(target_dir):
        shutil.rmtree(target_dir)

    os.makedirs(target_dir, exist_ok=True)

    for filename in SAMPLE_FILES:
        file_path = os.path.join(target_dir, filename)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"Sample content for {filename}\n")

    # Pre-populate a collision inside PDFs/ so we test "(1)" renaming
    pdfs_dir = os.path.join(target_dir, "PDFs")
    os.makedirs(pdfs_dir, exist_ok=True)
    with open(os.path.join(pdfs_dir, "duplicate.pdf"), "w", encoding="utf-8") as f:
        f.write("Existing PDF in destination\n")

    print(f"Sandbox ready at: {target_dir}")


if __name__ == "__main__":
    build_sandbox()