from cyprus_rag.db import get_conn


def test_database_connects_and_has_pgvector():
    with get_conn() as conn:
        assert conn.execute("SELECT 1").fetchone() == (1,)
        ext = conn.execute("SELECT extname FROM pg_extension WHERE extname='vector'").fetchone()
        assert ext == ("vector",)
