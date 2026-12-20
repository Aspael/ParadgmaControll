"""Ponto de entrada do Paradgma.exe (PyInstaller).

Sem argumentos abre o painel com o ícone na bandeja; com argumentos funciona como
o comando `paradgma` (ex.: Paradgma.exe pair).
"""

from app.__main__ import main

if __name__ == "__main__":
    main()
