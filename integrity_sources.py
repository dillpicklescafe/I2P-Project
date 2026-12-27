"""Read-only SQLite and disposable PostgreSQL readers for the integrity tools."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import file_digest
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit


class IntegritySourceError(ValueError):
    """A source could not be opened or certified without modifying it."""


@dataclass(frozen=True)
class Table:
    keys: tuple
    required: tuple
    optional: tuple = ()

    @property
    def columns(self):
        return self.required + self.optional


TABLES = {
    "users": Table(("id",),("id",)),
    "app_settings": Table(("name",),("name",)),
    "workouts": Table(("session_id",),("session_id","date","completed"),
                      ("user_id","goal","completed_at","elapsed_seconds","plan_json")),
    "workout_exercises": Table(("id",),("id","session_id","sets_completed"),
                              ("exercise_id","name","reps_completed","duration_minutes")),
    "active_workouts": Table(("user_id",),("user_id","session_id","workout_json","updated_at")),
    "paused_workouts": Table(("user_id","session_id"),("user_id","session_id","workout_json","updated_at")),
    "workout_previews": Table(("user_id","seed"),("user_id","seed","revision","preview_json","updated_at")),
    "workout_achievements": Table(("user_id","badge"),("user_id","badge","unlocked_at")),
    "coach_records": Table(("owner","id"),("owner","id","kind","revision","data","updated")),
}
REQUIRED_TABLES = frozenset({"users","workouts","workout_exercises"})
JSON_COLUMNS = frozenset({"plan_json","workout_json","preview_json","data"})


class IntegrityReader:
    """Only query identifiers listed in the LockIn schema contract."""

    def __init__(self, connection, engine):
        self.connection = connection
        self.engine = engine
        self.schema = self._schema()

    def _schema(self):
        if self.engine == "sqlite":
            names = {row[0] for row in self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            return {name:{row[1] for row in self.connection.execute(f'PRAGMA table_info("{name}")')}
                    for name in TABLES.keys() & names}
        schema = {}
        for name, column in self.connection.execute("""
            SELECT table_name,column_name FROM information_schema.columns
            WHERE table_schema='lockin' ORDER BY table_name,ordinal_position
        """):
            if name in TABLES:
                schema.setdefault(name,set()).add(column)
        return schema

    def rows(self,name):
        spec = TABLES[name]
        available = self.schema.get(name,set())
        if not set(spec.required) <= available:
            return
        columns = [field for field in spec.columns if field in available]
        selected = ", ".join(f'"{field}"' for field in columns)
        ordering = ", ".join(f'"{field}"' for field in spec.keys)
        query = f'SELECT {selected} FROM "{name}" ORDER BY {ordering}'
        if self.engine == "postgres":
            with self.connection.cursor(name=f"lockin_audit_{name}") as cursor:
                cursor.execute(query)
                for row in cursor:
                    yield dict(zip(columns,row))
        else:
            with closing(self.connection.execute(query)) as cursor:
                for row in cursor:
                    yield dict(zip(columns,row))

    def physical_issues(self):
        if self.engine == "sqlite":
            count = sum(row[0] != "ok" for row in self.connection.execute("PRAGMA quick_check"))
            if count:
                yield "error","sqlite_quick_check","database",count
            counts = {}
            for table,_,_,_ in self.connection.execute("PRAGMA foreign_key_check"):
                key = table if table in TABLES else "other_table"
                counts[key] = counts.get(key,0)+1
            for table,count in sorted(counts.items()):
                yield "error","sqlite_foreign_key",table,count
        else:
            for table,count in self.connection.execute("""
                SELECT r.relname,count(*) FROM pg_catalog.pg_constraint c
                JOIN pg_catalog.pg_class r ON r.oid=c.conrelid
                JOIN pg_catalog.pg_namespace n ON n.oid=r.relnamespace
                WHERE n.nspname='lockin' AND NOT c.convalidated GROUP BY r.relname
            """):
                yield "warning","postgres_constraint_unvalidated",table if table in TABLES else "other_table",count


@contextmanager
def sqlite_snapshot(path):
    try:
        source = Path(path).resolve(strict=True)
        if not source.is_file():
            raise IntegritySourceError("Choose a SQLite database file.")
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            yield IntegrityReader(db,"sqlite")
    except (OSError,sqlite3.Error) as error:
        raise IntegritySourceError("SQLite database could not be read.") from error


def local_address(url):
    if not isinstance(url,str) or not url.startswith(("postgres://","postgresql://")):
        raise IntegritySourceError("Provide a disposable loopback PostgreSQL URL.")
    try:
        parts = urlsplit(url)
        if parts.hostname not in {"127.0.0.1","localhost","::1"} or not parts.port or not parts.path.strip("/"):
            raise ValueError
    except ValueError as error:
        raise IntegritySourceError("Supply an explicit loopback host, port and database name.") from error
    return parts


@contextmanager
def postgres_snapshot(url):
    parts = local_address(url)
    try:
        import psycopg
        from psycopg.conninfo import conninfo_to_dict
    except (ImportError,OSError) as error:
        raise IntegritySourceError("The local PostgreSQL driver could not be loaded.") from error
    try:
        fields = conninfo_to_dict(url)
        if set(fields)-{"dbname","user","password","host","port","sslmode"}:
            raise IntegritySourceError("Use a direct PostgreSQL URL without service or transport overrides.")
        if fields.get("host") != parts.hostname or fields.get("port") != str(parts.port):
            raise IntegritySourceError("The URL specifies a different database address.")
        fields["hostaddr"] = "::1" if parts.hostname=="::1" else "127.0.0.1"
        with closing(psycopg.connect(**fields,connect_timeout=5)) as db:
            db.read_only = True
            db.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
            db.execute("SET LOCAL search_path TO lockin, pg_catalog")
            if db.execute("SHOW transaction_read_only").fetchone()[0]!="on":
                raise IntegritySourceError("PostgreSQL refused a read-only transaction.")
            yield IntegrityReader(db,"postgres")
    except psycopg.Error as error:
        raise IntegritySourceError("Disposable PostgreSQL could not be read.") from error


def file_identity(path):
    """Fingerprint a complete standalone copy, excluding a live WAL-backed file."""
    try:
        source=Path(path)
        wal=source.with_name(source.name+"-wal")
        if wal.is_file() and wal.stat().st_size:
            raise IntegritySourceError("Use a standalone backup copy without a nonempty WAL sidecar.")
        first=source.stat()
        if not source.is_file():
            raise IntegritySourceError("Choose a regular backup file.")
        with source.open("rb") as stream:
            digest=file_digest(stream,"sha256").hexdigest()
            size=stream.tell()
        last=source.stat()
        if size!=first.st_size or (first.st_size,first.st_mtime_ns,first.st_ino)!=(last.st_size,last.st_mtime_ns,last.st_ino):
            raise IntegritySourceError("The backup changed while it was being read.")
        return dict(version=1,artifact=source.name,bytes=size,sha256=digest)
    except OSError as error:
        raise IntegritySourceError("Backup file could not be read.") from error


def verify_identity(path,manifest_path):
    try:
        with Path(manifest_path).open(encoding="utf-8-sig") as manifest:
            text=manifest.read(16_385)
        if len(text)>16_384:
            raise ValueError
        saved=json.loads(text)
        if (not isinstance(saved,dict) or saved.get("version")!=1
                or type(saved.get("bytes")) is not int or saved["bytes"]<0
                or not isinstance(saved.get("sha256"),str) or len(saved["sha256"])!=64
                or any(char not in "0123456789abcdef" for char in saved["sha256"])):
            raise ValueError
    except (OSError,ValueError,TypeError,RecursionError) as error:
        raise IntegritySourceError("Provide a valid version 1 backup manifest.") from error
    actual=file_identity(path)
    if (saved["bytes"],saved["sha256"])!=(actual["bytes"],actual["sha256"]):
        raise IntegritySourceError("Backup size or checksum differs from the manifest.")
    return dict(**actual,verified=True)
