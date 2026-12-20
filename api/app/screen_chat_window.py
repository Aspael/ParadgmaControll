"""Janela de chat no PC, com visual de terminal, SEM ser um terminal.

Mostra as mensagens que os aparelhos enviam pela tela remota e deixa quem está
no PC responder. Nada aqui é executado: o texto só é exibido (widget Text do
tkinter). Não use cmd.exe para isso: o texto da mensagem viraria comando.

Roda como processo separado (python -m app.screen_chat_window), iniciado pelo
servidor:
- entrada padrão: uma mensagem JSON por linha {"name", "text", "time"};
  linha vazia ou fim da entrada (servidor fechou ou caiu) encerra a janela;
- saída padrão: cada resposta digitada no PC, uma linha JSON {"text"}.
"""

import ctypes
import json
import queue
import sys
import threading

from app._pipes import private_stdin

BG, FG, DIM, ACCENT, MINE = "#0c0c0c", "#e5e5e5", "#8a8a8a", "#f97316", "#4ade80"
FONT = ("Consolas", 11)


def main() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        pass

    import tkinter as tk

    channel = private_stdin()  # antes do Tk: o Tcl leria a entrada padrão
    sys.stdout.reconfigure(encoding="utf-8")
    incoming: queue.Queue[dict | None] = queue.Queue()

    def reader() -> None:
        for line in channel:
            line = line.strip()
            if not line:
                break
            try:
                incoming.put(json.loads(line))
            except ValueError:
                continue
        incoming.put(None)

    threading.Thread(target=reader, daemon=True).start()

    root = tk.Tk()
    root.title("ParadgmaControll — Chat")
    root.configure(bg=BG)
    root.geometry("460x320")
    root.minsize(320, 200)
    root.attributes("-topmost", True)

    # Barra de digitar PRIMEIRO e presa embaixo: senão a área de mensagens
    # ocupa a janela toda e o campo some.
    bar = tk.Frame(root, bg="#1a1a1a")
    bar.pack(side="bottom", fill="x")
    tk.Label(bar, text="PC >", bg="#1a1a1a", fg=MINE, font=FONT).pack(side="left", padx=(10, 0))
    entry = tk.Entry(bar, bg="#1a1a1a", fg=FG, insertbackground=FG, font=FONT, bd=0, relief="flat")
    entry.pack(side="left", fill="x", expand=True, ipady=8, padx=6)
    button = tk.Button(
        bar, text="Enviar", bg=ACCENT, fg="white", activebackground=ACCENT, activeforeground="white",
        font=("Segoe UI", 10, "bold"), bd=0, relief="flat", padx=14, cursor="hand2",
    )
    button.pack(side="right", fill="y")

    log = tk.Text(root, bg=BG, fg=FG, font=FONT, wrap="word", bd=0, padx=10, pady=8, height=10, state="disabled")
    log.tag_config("name", foreground=ACCENT)
    log.tag_config("mine", foreground=MINE)
    log.tag_config("time", foreground=DIM)
    log.pack(side="top", fill="both", expand=True)

    def write(parts: list[tuple[str, str]]) -> None:
        log.config(state="normal")
        for text, tag in parts:
            log.insert("end", text, tag)
        log.insert("end", "\n")
        log.see("end")
        log.config(state="disabled")

    write([("Chat da tela remota. Digite abaixo e aperte Enter para enviar.", "time")])
    write([("Somente texto: nada digitado aqui é executado.", "time")])

    def send(_: object = None) -> None:
        text = entry.get().strip()[:500]
        if not text:
            return
        entry.delete(0, "end")
        try:
            sys.stdout.write(json.dumps({"text": text}) + "\n")
            sys.stdout.flush()
        except OSError:
            root.destroy()

    entry.bind("<Return>", send)
    button.config(command=send)

    def tick() -> None:
        arrived = False
        while True:
            try:
                msg = incoming.get_nowait()
            except queue.Empty:
                break
            if msg is None:
                root.destroy()
                return
            if msg.get("system"):
                write([(f"* {msg.get('text', '')}", "time")])
                arrived = True
                continue
            tag = "mine" if msg.get("pc") else "name"
            write([(f"[{msg.get('time', '')}] ", "time"), (f"{msg.get('name', '?')}: ", tag), (str(msg.get("text", "")), "")])
            arrived = arrived or not msg.get("pc")
        if arrived:
            root.deiconify()
            root.lift()
            root.attributes("-topmost", True)
            entry.focus_force()  # já pronto para digitar
        root.after(250, tick)

    tick()
    entry.focus_set()
    root.mainloop()


if __name__ == "__main__":
    main()
