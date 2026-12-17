from .llm import ask

SYSTEM = (
    "You rewrite questions into search queries for an index of Aditya Birla Capital "
    "annual reports (financial statements, notes to accounts, management discussion, "
    "board and governance reports). Rewrite the question as one self-contained search "
    "query using the vocabulary those documents use, for example 'total assets' -> "
    "'Balance Sheet total assets', 'profit' -> 'Profit after tax, Statement of Profit "
    "and Loss'. Rules: keep every number, fiscal year, and the words standalone or "
    "consolidated exactly as given; never add a fiscal year or basis the question does "
    "not mention; do not answer the question; output only the query, at most 25 words."
)


def make_rewriter():
    def rewrite(question):
        try:
            out = ask(SYSTEM, question)
        except Exception as e:                       # rate limit, network, etc.
            print(f"[rewriter] using original question ({type(e).__name__})")
            return question
        return out.strip('"') or question

    return rewrite