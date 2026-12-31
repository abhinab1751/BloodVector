"""Compare word matching with the local model. The first run downloads about 31 MB."""
from tempfile import TemporaryDirectory

from bloodvector import AgentMemory, BloodVector, LocalEmbedding

MEMORIES = [
    "I cycle to work every day.",
    "My daughter is allergic to peanuts.",
    "I adopted a golden retriever last month.",
    "My laptop screen is cracked.",
]
QUESTIONS = [
    "How do I commute?",
    "What food should we avoid for the kids?",
    "Do I have any pets?",
    "What is wrong with my computer?",
]


def main():
    with TemporaryDirectory() as path, BloodVector(path) as db:
        words = AgentMemory("assistant", "abhinab", db=db)
        meaning = AgentMemory("assistant", "abhinab", db=db, embed=LocalEmbedding())
        for text in MEMORIES:
            words.remember(text)
            meaning.remember(text)
        for question in QUESTIONS:
            print(question)
            print("  word matching:", words.recall(question, top_k=1)[0].text)
            print("  local model:  ", meaning.recall(question, top_k=1)[0].text)


if __name__ == "__main__":
    main()
