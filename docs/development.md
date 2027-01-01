# Development

## Set up

Needs Python 3.12 and Docker. In Google Cloud Shell, `bash scripts/cloud_shell.sh` does everything. In GitHub
Codespaces, `.devcontainer/` does. Anywhere else:

```bash
docker run -d --name documind-db -p 127.0.0.1:5432:5432 -e POSTGRES_USER=documind \
    -e POSTGRES_PASSWORD=documind -e POSTGRES_DB=documind pgvector/pgvector:pg16
export DATABASE_URL=postgresql://documind:documind@localhost:5432/documind
pip install -r requirements.txt
python scripts/setup_database.py
```

The AI is asked through [Sentinel](https://github.com/suyogkadam1996/sentinel-llm-gateway). It needs `GROQ_API_KEY`
and `LLM_API_KEY` (a Gemini key) in the environment.

## The web app

```bash
bash scripts/start_sentinel.sh      # terminal 1
streamlit run ui/app.py             # terminal 2, port 8501
```

Without terminal 1, the app starts its own Sentinel, as it does online.

## Commands

```bash
python scripts/documents.py add data/invoices/brettner.pdf         # one file or several
python scripts/documents.py list                                   # waiting ones first
python scripts/documents.py show 2002                              # all fields and checks
python scripts/documents.py correct 2002 "due date" "20.01.2027"   # the AI misread a field
python scripts/documents.py approve 2002 "agreed by phone"
python scripts/documents.py reject 2002 "wrong total"
python scripts/documents.py booked                                 # the accounting system
python scripts/documents.py deadlines                              # contracts: last day to cancel
python scripts/documents.py claims                                 # approved refunds
python scripts/read_invoice.py data/invoices/brettner.pdf          # only read and check, no database
python -m pytest                                                   # needs PostgreSQL, no AI key
```

## The exam

```bash
python scripts/exam.py            # take it, or go on where it stopped; about 60 AI questions
python scripts/exam.py --report   # only show the results
```

Commit `data/exam/results.json` afterwards. If the exam documents or the AI's instructions change, a test
fails until the exam is taken again (`--restart`).

## The mailbox in the cloud

[infra/README.md](../infra/README.md): building it with Terraform on a free copy of AWS, sending documents through it.

## Example documents

`scripts/make_invoices.py`, `make_documents.py`, `make_claims.py` and `make_exam.py` draw them. The chairs were
made with Blender (`draw_chairs.py`). The diagrams come from `docs/images/source/make_diagrams.py`
(`pip install playwright`).

## Put it online

Streamlit Community Cloud runs the web app, Neon the database. Both have a free plan.

1. **Neon:** create a project named `documind` and copy its connection string.
2. **Streamlit Cloud:** *Create app* from this repository, branch `main`, file `ui/app.py`. Under *Advanced
   settings* choose Python 3.12 and add the secrets:

   ```toml
   DATABASE_URL = "postgresql://..."
   GROQ_API_KEY = "..."
   LLM_API_KEY = "..."
   ```

The app creates its tables and the demo accounts, and downloads one exact version of Sentinel.
