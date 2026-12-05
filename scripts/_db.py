import os, pathlib, psycopg

ROOT = pathlib.Path(__file__).resolve().parent.parent


def env():
    e = {}
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                e[k.strip()] = v.strip()
    e.update({k: v for k, v in os.environ.items() if k in e or k.startswith("POSTGRES") or k in ("DATABASE_URL", "USER_NAME")})
    return e


def connect():
    e = env()
    url = e.get("DATABASE_URL") or "postgresql://{u}:{p}@{h}:{port}/{d}".format(
        u=e["POSTGRES_USER"], p=e["POSTGRES_PASSWORD"], h=e.get("POSTGRES_HOST", "localhost"),
        port=e.get("POSTGRES_PORT", "5432"), d=e["POSTGRES_DB"])
    return psycopg.connect(url, autocommit=True)
