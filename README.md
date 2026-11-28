# AI Shopping Assistant

A prototype grocery shopping assistant built with LangChain, GroqCloud's
`openai/gpt-oss-120b` model, Streamlit, and SQLite. It can search the seeded
catalog by keywords, price, organic status, and average customer rating. When
you explicitly ask it to order one unambiguous product, it inserts a record
into the SQLite `orders` table; no payment or shipping is performed.

## Run locally

1. Install [uv](https://docs.astral.sh/uv/).
2. Create `.env` from `.env.example` and set `GROQ_API_KEY`.
3. From this directory, run:

   ```powershell
   uv sync
   uv run streamlit run app.py
   ```

The database is created and seeded at `resources/store.db` on startup. Set
`DB_PATH` to use a different SQLite database file.

Example: “Find organic honey under $20 with a 4.5+ rating.” To place a
prototype order, ask to order one of the returned products by name.
