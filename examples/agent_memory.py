"""Offline walkthrough. No network calls, credentials or persistent demo files."""
from tempfile import TemporaryDirectory

from bloodvector import AgentMemory, BloodVector


def main():
    with TemporaryDirectory() as path:
        with BloodVector(path) as db:
            assistant = AgentMemory("assistant", "abhinab", db=db)
            research = AgentMemory("research", "abhinab", db=db)
            key = assistant.remember("I prefer Python for development.",
                                     metadata={"topic": "coding"}, importance=0.9)
            assistant.remember("I play football on weekends.", ttl_seconds=3600)
            results = assistant.recall("Which language do I prefer?", filters={"topic": "coding"})
            print("Preference:", results[0].text)
            print("Other agent sees:", research.recall("Python"))
            db.checkpoint()

        with AgentMemory("assistant", "abhinab", path=path) as reopened:
            print("After reopening:", reopened.recall("Python", top_k=1)[0].text)
            print("Forgot preference:", reopened.forget(key))
            print("Coding memories left:", reopened.recall("Python", filters={"topic": "coding"}))


if __name__ == "__main__":
    main()
