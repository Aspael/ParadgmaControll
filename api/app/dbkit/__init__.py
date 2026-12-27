"""dbkit: troca o SQLite pelo Postgres (e volta) sem mudar as consultas do programa.

    db = open_database("dados/app.db", SCHEMA)                       # SQLite
    db = open_database("postgresql://ana@localhost/app", SCHEMA)     # Postgres
    with db.connect() as conn:                                       # transação: commit no fim, rollback no erro
        conn.execute("INSERT INTO notas (texto) VALUES (?)", ("oi",))
        for row in conn.execute("SELECT * FROM notas"):
            print(row["texto"])
    copy(origem, destino)                                            # leva os dados de um para o outro

O SQL é escrito uma vez, no dialeto do SQLite, dentro deste subconjunto:
- parâmetros com `?`; colunas TEXT, INTEGER e REAL; `INTEGER PRIMARY KEY AUTOINCREMENT`;
- `ON CONFLICT ... DO UPDATE`, `RETURNING` (em vez de lastrowid), índices parciais e `rowid`;
- coluna nova entra só no `CREATE TABLE`, com DEFAULT: os bancos que já existem ganham a coluna ao abrir;
- nada de PRAGMA, `INSERT OR REPLACE`, soma de booleano nem funções só do SQLite.

Não depende do resto do Paradgma: a pasta pode ser copiada para outro projeto.
O driver do Postgres (psycopg) só é carregado se for usado.
"""

from app.dbkit.base import Connection, Database, DatabaseError, IntegrityError, Row
from app.dbkit.copying import copy
from app.dbkit.opening import open_database

__all__ = ["Connection", "Database", "DatabaseError", "IntegrityError", "Row", "copy", "open_database"]
