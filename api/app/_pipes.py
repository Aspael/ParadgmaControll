"""Canal de mensagens das janelas do PC (faixa de aviso e chat).

O Tcl/Tk no Windows também lê a entrada padrão do processo e "rouba" as linhas
(a janela recebia um fim de entrada falso e fechava). Por isso, antes de criar
o Tk, o canal vai para um descritor privado e a entrada padrão passa a ser NUL.
"""

import os
from typing import TextIO


def private_stdin() -> TextIO:
    fd = os.dup(0)
    nul = os.open(os.devnull, os.O_RDONLY)
    os.dup2(nul, 0)  # no Windows, também troca o handle padrão (SetStdHandle)
    os.close(nul)
    return open(fd, encoding="utf-8", newline=None)  # noqa: SIM115 - fica aberto até o fim do processo
