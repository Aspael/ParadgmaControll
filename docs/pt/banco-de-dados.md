# Banco de dados

<sub>[Índice](README.md) · <img src="../assets/flags/br.svg" height="12" alt=""> Português · [<img src="../assets/flags/us.svg" height="12" alt=""> English](../en/database.md)</sub>

O Paradgma guarda tudo em **SQLite**: um arquivo em `%APPDATA%\Paradgma\paradgma.db`, sem instalar nada. Quem preferir pode usar **PostgreSQL**. As funções são as mesmas nos dois.

## Trocar para o Postgres

1. Crie um banco vazio no Postgres: `CREATE DATABASE paradgma;`
2. Instale o driver, na pasta `api`: `uv tool install --editable ".[desktop,postgres]"`
3. Coloque o endereço no `config.toml`, **sem a senha**:

   ```toml
   [database]
   url = "postgresql://usuario@localhost:5432/paradgma"
   ```

4. Guarde a senha no Windows e abra um terminal novo: `setx PARADGMA_DB_PASSWORD "sua-senha"`
5. Feche o Paradgma e copie os dados:

   ```bash
   paradgma db status        # testa a conexão
   paradgma db to-postgres   # copia tudo do SQLite
   ```

A cópia roda numa transação só e confere a quantidade de linhas de cada tabela. Se o Postgres já tiver dados, nada é copiado. O arquivo do SQLite não é alterado.

## Voltar para o SQLite

Com o Paradgma fechado, rode `paradgma db to-sqlite` e depois deixe `url = ""`. O `paradgma.db` antigo é guardado com a data no nome.

## Segurança

- A senha não é aceita no `config.toml`, só na variável `PARADGMA_DB_PASSWORD`.
- Servidor em outro computador usa conexão cifrada (`sslmode=require`). Para conferir também o certificado, acrescente `?sslmode=verify-full` ao endereço.
- Use um Postgres só seu: quem lê o banco vê os planos, o histórico e os hashes dos aparelhos.

## Para quem programa: `dbkit`

A troca é feita por uma biblioteca do projeto, em `api/app/dbkit`. Ela não depende do resto do Paradgma, então a pasta pode ir para outro programa (ajuste só o `app.dbkit` dos imports).

```python
from app.dbkit import open_database

db = open_database("dados.db", SCHEMA)                          # SQLite
db = open_database("postgresql://ana@localhost/app", SCHEMA)    # Postgres

with db.connect() as conn:      # commit no fim, rollback se der erro
    conn.execute("INSERT INTO notas (texto) VALUES (?)", ("oi",))
```

O SQL é escrito uma vez, no dialeto do SQLite, e traduzido para o Postgres. Uma coluna nova entra só no `CREATE TABLE` do schema, com `DEFAULT`: os bancos que já existem ganham a coluna ao abrir, sem perder dados. As regras do que pode ser usado estão em `api/app/dbkit/__init__.py`.

Para rodar os testes também no Postgres, aponte para um banco **só de teste**: ele é apagado a cada teste.

```bash
PARADGMA_TEST_POSTGRES=postgresql://postgres@127.0.0.1:5432/teste uv run pytest
```
