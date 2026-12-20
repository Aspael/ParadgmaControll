"""Faixa de aviso no PC: "Sua tela está sendo vista remotamente".

Roda como processo separado (python -m app.screen_indicator), iniciado pelo
servidor enquanto alguém vê a tela. Cada linha recebida na entrada padrão é o
texto da faixa; linha vazia ou fim da entrada (servidor fechou ou caiu) encerra.
"""

import ctypes
import queue
import sys
import threading

from app._pipes import private_stdin

RED = "#b91c1c"


def main() -> None:
    try:  # nitidez e posição corretas com escala de tela (125%, 150%...)
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        pass

    import tkinter as tk

    channel = private_stdin()  # antes do Tk: o Tcl leria a entrada padrão
    lines: queue.Queue[str | None] = queue.Queue()

    def reader() -> None:
        for line in channel:
            lines.put(line.rstrip("\r\n"))
        lines.put(None)

    threading.Thread(target=reader, daemon=True).start()

    root = tk.Tk()
    root.withdraw()
    root.title("ParadgmaControll")
    root.overrideredirect(True)  # sem borda nem botão de fechar
    root.attributes("-topmost", True)
    root.configure(bg=RED)
    label = tk.Label(root, text="", fg="white", bg=RED, font=("Segoe UI", 10, "bold"), padx=16, pady=6)
    label.pack()

    def tick() -> None:
        while True:
            try:
                text = lines.get_nowait()
            except queue.Empty:
                break
            if not text:
                root.destroy()
                return
            label.config(text=text)
            root.update_idletasks()
            root.geometry(f"+{(root.winfo_screenwidth() - root.winfo_reqwidth()) // 2}+0")
            root.deiconify()
        root.attributes("-topmost", True)
        root.lift()
        root.after(300, tick)

    tick()
    root.mainloop()


if __name__ == "__main__":
    main()
