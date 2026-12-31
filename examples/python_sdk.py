"""A repeatable offline example with a real temporary disk database."""
from tempfile import TemporaryDirectory

from bloodvector import BloodVector


def main():
    with TemporaryDirectory() as directory:
        with BloodVector(directory) as db:
            db.create_collection("documents", dimension=3)
            db.insert("documents", "doc1", [0.1, 0.5, 0.9])
            db.insert("documents", "doc2", [0.9, 0.1, 0.0])
            db.insert("documents", "doc3", [-0.2, -0.4, -0.8])
            query = [0.2, 0.4, 0.8]
            print("Exact:", db.search("documents", query, top_k=2))
            db.build_hnsw("documents")
            print("HNSW:", db.search("documents", query, top_k=1, ef_search=2))
            db.checkpoint()

        with BloodVector(directory) as reopened:
            print("Records after reopening:", reopened.count("documents"))


if __name__ == "__main__":
    main()
