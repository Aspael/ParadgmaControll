# Database

<sub>[Index](README.md) · [<img src="../assets/flags/br.svg" height="12" alt=""> Português](../pt/banco-de-dados.md) · <img src="../assets/flags/us.svg" height="12" alt=""> English</sub>

Paradgma keeps everything in **SQLite**: one file at `%APPDATA%\Paradgma\paradgma.db`, with nothing to install. If you prefer, you can use **PostgreSQL**. The features are the same on both.

## Switch to Postgres

1. Create an empty database in Postgres: `CREATE DATABASE paradgma;`
2. Install the driver, in the `api` folder: `uv tool install --editable ".[desktop,postgres]"`
3. Put the address in `config.toml`, **without the password**:

   ```toml
   [database]
   url = "postgresql://user@localhost:5432/paradgma"
   ```

4. Store the password in Windows and open a new terminal: `setx PARADGMA_DB_PASSWORD "your-password"`
5. Close Paradgma and copy the data:

   ```bash
   paradgma db status        # tests the connection
   paradgma db to-postgres   # copies everything from SQLite
   ```

The copy runs in a single transaction and checks the row count of each table. If Postgres already has data, nothing is copied. The SQLite file is not changed.

## Go back to SQLite

With Paradgma closed, run `paradgma db to-sqlite` and then set `url = ""`. The old `paradgma.db` is kept with the date in its name.

## Security

- The password is not accepted in `config.toml`, only in the `PARADGMA_DB_PASSWORD` variable.
- A server on another computer uses an encrypted connection (`sslmode=require`). To also check the certificate, add `?sslmode=verify-full` to the address.
- Use a Postgres of your own: anyone who can read the database sees the plans, the history and the device hashes.

## For developers: `dbkit`

The switch is done by a library of this project, in `api/app/dbkit`. It does not depend on the rest of Paradgma, so the folder can go into another program (just adjust `app.dbkit` in the imports).

```python
from app.dbkit import open_database

db = open_database("data.db", SCHEMA)                           # SQLite
db = open_database("postgresql://ana@localhost/app", SCHEMA)    # Postgres

with db.connect() as conn:      # commit at the end, rollback on error
    conn.execute("INSERT INTO notes (text) VALUES (?)", ("hi",))
```

SQL is written once, in the SQLite dialect, and translated for Postgres. A new column goes only in the schema's `CREATE TABLE`, with a `DEFAULT`: existing databases get the column when opened, without losing data. The rules on what can be used are in `api/app/dbkit/__init__.py`.

To run the tests on Postgres too, point to a **test-only** database: it is wiped on every test.

```bash
PARADGMA_TEST_POSTGRES=postgresql://postgres@127.0.0.1:5432/test uv run pytest
```
