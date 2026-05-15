from pathlib import Path

from services.embedder import create_vector_store
from services.pdf_loader import load_and_split_pdf


def main() -> None:
    uploads = Path("uploads")
    if not uploads.exists():
        raise SystemExit("uploads/ directory not found; place PDFs in uploads/")

    all_chunks = []
    for pdf in sorted(uploads.glob("*.pdf")):
        print(f"Reading: {pdf}")
        chunks = load_and_split_pdf(pdf)
        department = pdf.stem.split("_")[0]
        for chunk in chunks:
            chunk.metadata["department"] = department
        all_chunks.extend(chunks)

    if not all_chunks:
        raise SystemExit("No PDF pages found in uploads/ - add PDFs and retry.")

    print(f"Creating FAISS index for {len(all_chunks)} chunks...")
    create_vector_store(all_chunks)
    print("Index saved to vectorstore/faiss_index")


if __name__ == "__main__":
    main()
