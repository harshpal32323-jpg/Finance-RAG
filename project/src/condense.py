from project.llm import ask

SYSTEM = (
    "Given a chat history and a new user message about Aditya Birla Capital's annual "
    "reports, rewrite the new message as one standalone question that makes sense "
    "without the history. Rules: if the message is already standalone, return it "
    "unchanged; carry over the fiscal year, the standalone/consolidated basis and the "
    "subject from the history only when the new message depends on them; if the new "
    "message names a different fiscal year or basis, use that one instead; write fiscal "
    "years the way the user did (for example FY24); do not answer the question; output "
    "only the question."
)


def make_condenser():
    def condense(question, history):
        """history: list of (role, text) tuples. condense.ok is False when Gemini failed
        and the raw question was used instead."""
        condense.ok = True
        if not history:
            return question
        transcript = "\n".join(f"{role}: {text[:500]}" for role, text in history[-6:])
        try:
            out = ask(SYSTEM, f"Chat history:\n{transcript}\n\nNew message: {question}")
        except Exception as e:
            condense.ok = False
            print(f"[condenser] using the raw question ({type(e).__name__})")
            return question
        return out.strip('"') or question

    condense.ok = True
    return condense