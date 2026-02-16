"""Execute SQL queries safely against DuckDB.

Safety layers (defense-in-depth):
  1. Strip comments and normalize whitespace
  2. Whitelist: only SELECT / WITH ... SELECT allowed
  3. Table whitelist: only medicaid, nppes views
  4. Function whitelist: only safe aggregate/scalar functions
  5. Dangerous-token blocklist (file I/O, system access)
  6. LIMIT injection / cap at MAX_ROWS
  7. Query timeout via DuckDB statement_timeout
  8. Sanitised error messages (no paths, no schema leaks)
"""

import logging
import re

from backend.data.connection import get_db

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configurable constants
# ---------------------------------------------------------------------------
MAX_ROWS: int = 1000
QUERY_TIMEOUT_SECONDS: int = 30

# ---------------------------------------------------------------------------
# Whitelists
# ---------------------------------------------------------------------------
ALLOWED_TABLES: set[str] = {"medicaid", "nppes"}

ALLOWED_FUNCTIONS: set[str] = {
    # Aggregates
    "SUM",
    "COUNT",
    "AVG",
    "MIN",
    "MAX",
    # Numeric
    "ROUND",
    "ABS",
    "CEIL",
    "FLOOR",
    # Null handling
    "COALESCE",
    "NULLIF",
    "IFNULL",
    # Type casting
    "CAST",
    "TRY_CAST",
    # String
    "SUBSTRING",
    "LEFT",
    "RIGHT",
    "UPPER",
    "LOWER",
    "TRIM",
    "LENGTH",
    "CONCAT",
    "REPLACE",
    "LPAD",
    "RPAD",
    "LTRIM",
    "RTRIM",
    "CONTAINS",
    "STARTS_WITH",
    "ENDS_WITH",
    "REGEXP_MATCHES",
    "STRING_AGG",
    "LIST_AGG",
    # Date / time
    "DATE_PART",
    "EXTRACT",
    "STRFTIME",
    "DATE_TRUNC",
    "CURRENT_DATE",
    "CURRENT_TIMESTAMP",
    "NOW",
    "YEAR",
    "MONTH",
    "DAY",
    # Window helpers (used with OVER)
    "ROW_NUMBER",
    "RANK",
    "DENSE_RANK",
    "NTILE",
    "LAG",
    "LEAD",
    "FIRST_VALUE",
    "LAST_VALUE",
    # Conditional
    "CASE",
    "WHEN",
    "THEN",
    "ELSE",
    "END",
    "IIF",
    # Boolean (DuckDB)
    "BOOL_AND",
    "BOOL_OR",
    # Misc safe
    "GREATEST",
    "LEAST",
    "TYPEOF",
}

# Tokens that must NEVER appear in agent SQL (case-insensitive check).
# Covers file I/O, extension loading, system access.
DANGEROUS_TOKENS: set[str] = {
    # File I/O
    "READ_CSV",
    "READ_CSV_AUTO",
    "READ_PARQUET",
    "READ_JSON",
    "READ_JSON_AUTO",
    "READ_TEXT",
    "READ_BLOB",
    "WRITE_CSV",
    "WRITE_PARQUET",
    # File system / glob
    "GLOB",
    "LIST_FILES",
    # Import / export
    "COPY",
    "EXPORT",
    "IMPORT",
    # Database manipulation
    "ATTACH",
    "DETACH",
    "LOAD",
    "INSTALL",
    # Settings / introspection
    "PRAGMA",
    "CURRENT_SETTING",
    "SET ",
    # DDL (defense-in-depth; whitelist already blocks these)
    "DROP",
    "DELETE",
    "INSERT",
    "UPDATE",
    "ALTER",
    "CREATE",
    "TRUNCATE",
    "MERGE",
    "REPLACE INTO",
    # Prepared statements / execute
    "PREPARE",
    "EXECUTE",
    "DEALLOCATE",
    # Transactions
    "BEGIN",
    "COMMIT",
    "ROLLBACK",
    # System tables
    "INFORMATION_SCHEMA",
    "PG_CATALOG",
    "DUCKDB_",
    "SQLITE_MASTER",
    "SQLITE_SCHEMA",
}

# ---------------------------------------------------------------------------
# SQL normalisation helpers
# ---------------------------------------------------------------------------
_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_LINE_COMMENT = re.compile(r"--[^\n]*")
_WHITESPACE = re.compile(r"\s+")


def _strip_comments_and_normalise(sql: str) -> str:
    """Remove SQL comments and collapse whitespace."""
    sql = _BLOCK_COMMENT.sub(" ", sql)
    sql = _LINE_COMMENT.sub(" ", sql)
    sql = _WHITESPACE.sub(" ", sql)
    return sql.strip()


# ---------------------------------------------------------------------------
# Validation pipeline
# ---------------------------------------------------------------------------


def _validate_statement_type(normalised: str) -> str | None:
    """Only allow SELECT or WITH ... SELECT.  Returns error string or None."""
    upper = normalised.upper()
    if upper.startswith("SELECT"):
        return None
    if upper.startswith("WITH"):
        # Ensure there is a SELECT somewhere after the CTE(s)
        if "SELECT" in upper:
            return None
        return "Only SELECT queries are allowed (WITH must contain a SELECT)"
    return "Only SELECT queries are allowed"


def _validate_no_dangerous_tokens(normalised: str) -> str | None:
    """Reject queries containing dangerous tokens.  Returns error or None."""
    upper = normalised.upper()
    for token in DANGEROUS_TOKENS:
        # Use word-boundary matching so e.g. "UPDATED_AT" doesn't match "UPDATE"
        # For tokens ending with space (like "SET "), match literally.
        if token.endswith(" "):
            if token in upper:
                return f"Disallowed operation: {token.strip()}"
        else:
            pattern = r"\b" + re.escape(token) + r"\b"
            if re.search(pattern, upper):
                return f"Disallowed operation: {token}"
    return None


def _validate_tables(normalised: str) -> str | None:
    """Ensure only whitelisted tables/views are referenced.

    Strategy: find all FROM / JOIN targets and verify each is in ALLOWED_TABLES.
    This catches FROM <table>, JOIN <table>, and comma-join syntax.
    """
    upper = normalised.upper()

    # Extract tokens following FROM or JOIN (handles aliases)
    # Pattern: FROM|JOIN followed by identifier (possibly schema-qualified)
    table_refs = re.findall(r"(?:FROM|JOIN)\s+([A-Z_][A-Z0-9_.]*)", upper)
    # Also catch comma-joins: FROM medicaid m, nppes n
    # After initial FROM table, look for comma-separated identifiers
    comma_join_pattern = re.compile(
        r"FROM\s+([A-Z_][A-Z0-9_.]*(?:\s+[A-Z_][A-Z0-9_]*)?\s*"
        r"(?:,\s*([A-Z_][A-Z0-9_.]*(?:\s+[A-Z_][A-Z0-9_]*)?))*)",
    )
    for m in comma_join_pattern.finditer(upper):
        full = m.group(0)
        # Pull all identifiers after FROM, split on comma
        after_from = full[4:].strip()  # skip "FROM"
        for part in after_from.split(","):
            ident = part.strip().split()[0] if part.strip() else ""
            if ident:
                table_refs.append(ident)

    # De-duplicate and validate
    seen: set[str] = set()
    for ref in table_refs:
        # Strip schema prefix if present (e.g. main.medicaid → medicaid)
        table_name = ref.split(".")[-1].upper()
        if table_name in seen:
            continue
        seen.add(table_name)
        if table_name not in {t.upper() for t in ALLOWED_TABLES}:
            return f"Access to table '{table_name.lower()}' is not allowed"
    return None


def _validate_functions(normalised: str) -> str | None:
    """Only allow whitelisted function calls.

    Finds all `IDENTIFIER(` patterns and checks against ALLOWED_FUNCTIONS.
    Skips SQL keywords that look like functions (e.g. IN(...), EXISTS(...)).
    """
    upper = normalised.upper()

    # SQL keywords that can precede parentheses but aren't functions
    sql_keywords_with_parens = {
        "IN",
        "EXISTS",
        "NOT",
        "AND",
        "OR",
        "BETWEEN",
        "LIKE",
        "VALUES",
        "ON",
        "WHERE",
        "HAVING",
        "AS",
        "OVER",
        "PARTITION",
        "ORDER",
        "GROUP",
        "DISTINCT",
        "ALL",
        "ANY",
        "SOME",
        "UNION",
        "INTERSECT",
        "EXCEPT",
        "LIMIT",
        "OFFSET",
        "ASC",
        "DESC",
        "NULLS",
        "FIRST",
        "LAST",
        "BY",
        "FILTER",
        "WITHIN",
    }

    # Also allow CASE/WHEN/THEN/ELSE/END which are in ALLOWED_FUNCTIONS
    combined_allowed = ALLOWED_FUNCTIONS | sql_keywords_with_parens

    # Match word followed by opening paren (with optional whitespace)
    func_calls = re.findall(r"\b([A-Z_][A-Z0-9_]*)\s*\(", upper)

    for func in func_calls:
        if func not in combined_allowed:
            return f"Function '{func}' is not allowed"
    return None


def _inject_limit(normalised: str) -> str:
    """Ensure query has a LIMIT clause capped at MAX_ROWS."""
    upper = normalised.upper()

    # Check for existing LIMIT
    limit_match = re.search(r"\bLIMIT\s+(\d+)", upper)
    if limit_match:
        existing = int(limit_match.group(1))
        if existing > MAX_ROWS:
            # Replace the over-sized limit
            normalised = (
                normalised[: limit_match.start()]
                + f"LIMIT {MAX_ROWS}"
                + normalised[limit_match.end() :]
            )
        return normalised

    # No LIMIT present -- append one.
    # Strip trailing semicolon first.
    sql = normalised.rstrip(";").rstrip()
    return f"{sql} LIMIT {MAX_ROWS}"


# ---------------------------------------------------------------------------
# Error sanitisation
# ---------------------------------------------------------------------------

# Patterns to scrub from DuckDB error messages before returning to frontend.
_PATH_PATTERN = re.compile(r"(/[^\s:]+)")
_TABLE_STRUCT = re.compile(r"Columns:.*", re.DOTALL)
_CATALOG_INFO = re.compile(r"Catalog\s+Error:?\s*", re.IGNORECASE)

_ERROR_MAP: list[tuple[re.Pattern, str]] = [
    (
        re.compile(r"Binder Error.*column.*not found", re.I),
        "Query error: referenced column does not exist",
    ),
    (
        re.compile(r"Binder Error.*table.*not found", re.I),
        "Query error: referenced table does not exist",
    ),
    (re.compile(r"Parser Error", re.I), "Query error: SQL syntax is invalid"),
    (re.compile(r"Conversion Error", re.I), "Query error: data type conversion failed"),
    (re.compile(r"Out of Memory", re.I), "Query error: query exceeded memory limits"),
    (re.compile(r"TIMEOUT", re.I), "Query error: query exceeded time limit"),
    (re.compile(r"Permission", re.I), "Query error: permission denied"),
]


def _sanitise_error(exc: Exception) -> str:
    """Return a safe, generic error message for the frontend."""
    raw = str(exc)
    for pattern, safe_msg in _ERROR_MAP:
        if pattern.search(raw):
            return safe_msg
    # Fallback: generic message (never leak raw details)
    return "Query error: query could not be executed"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def validate_sql(sql: str) -> tuple[str | None, str]:
    """Validate and normalise agent-generated SQL.

    Returns (error_message | None, normalised_sql).
    If error_message is not None, the query must be rejected.
    """
    normalised = _strip_comments_and_normalise(sql)

    if not normalised:
        return ("Empty query", "")

    # 1. Statement type whitelist
    err = _validate_statement_type(normalised)
    if err:
        return (err, normalised)

    # 2. Dangerous tokens
    err = _validate_no_dangerous_tokens(normalised)
    if err:
        return (err, normalised)

    # 3. Table whitelist
    err = _validate_tables(normalised)
    if err:
        return (err, normalised)

    # 4. Function whitelist
    err = _validate_functions(normalised)
    if err:
        return (err, normalised)

    # 5. Inject / cap LIMIT
    normalised = _inject_limit(normalised)

    return (None, normalised)


def execute_sql(sql: str) -> dict:
    """Validate, then execute a SQL query and return results.

    Returns: { columns: [...], rows: [...], row_count: int, truncated: bool }
    On validation or execution failure: { error: "...", columns: [], rows: [], row_count: 0 }
    """
    # --- Validation ---
    error, safe_sql = validate_sql(sql)
    if error:
        log.warning("SQL rejected: %s | original: %s", error, sql[:200])
        return {
            "error": error,
            "columns": [],
            "rows": [],
            "row_count": 0,
        }

    # --- Execution ---
    try:
        con = get_db()

        # Set per-query timeout (DuckDB resets after query completes)
        con.execute(f"SET statement_timeout = '{QUERY_TIMEOUT_SECONDS}s'")

        result = con.execute(safe_sql)
        columns = [desc[0] for desc in result.description]
        rows = result.fetchmany(MAX_ROWS + 1)

        truncated = len(rows) > MAX_ROWS
        if truncated:
            rows = rows[:MAX_ROWS]

        # Convert to JSON-serialisable dicts
        serialised: list[dict] = []
        for row in rows:
            record: dict = {}
            for col, val in zip(columns, row):
                if val is None:
                    record[col] = None
                elif isinstance(val, (int, float, str, bool)):
                    record[col] = val
                else:
                    record[col] = str(val)
            serialised.append(record)

        return {
            "columns": columns,
            "rows": serialised,
            "row_count": len(serialised),
            "truncated": truncated,
        }

    except Exception as exc:
        log.error("SQL execution error: %s | query: %s", exc, safe_sql[:200])
        return {
            "error": _sanitise_error(exc),
            "columns": [],
            "rows": [],
            "row_count": 0,
        }
