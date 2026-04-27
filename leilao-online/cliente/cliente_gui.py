import socket
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import grpc
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import leilao_pb2
import leilao_pb2_grpc

# ─── Configurações ────────────────────────────────────────
SERVIDOR_HOST = os.getenv("SERVIDOR_HOST", "localhost")
PORTA_UDP     = 9100
PORTA_GRPC    = 50052

# ─── Cores ────────────────────────────────────────────────
BG       = "#1e1e2e"
BG2      = "#181825"
BG3      = "#313244"
AZUL     = "#89b4fa"
VERDE    = "#a6e3a1"
VERMELHO = "#f38ba8"
LARANJA  = "#fab387"
AMARELO  = "#f9e2af"
TEXTO    = "#cdd6f4"
CINZA    = "#a6adc8"

class LeilaoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("🏷️ Leilão Online Distribuído")
        self.root.geometry("950x700")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)

        self.sock     = None
        self.nome     = None
        self.servidor = (SERVIDOR_HOST, PORTA_UDP)
        self.canal_grpc = None
        self.stub       = None

        self.build_login()

    def grpc_connect(self):
        self.canal_grpc = grpc.insecure_channel(f"{SERVIDOR_HOST}:{PORTA_GRPC}")
        self.stub = leilao_pb2_grpc.LeilaoServiceStub(self.canal_grpc)

    # ─── LOGIN ────────────────────────────────────────────
    def build_login(self):
        self.login_frame = tk.Frame(self.root, bg=BG)
        self.login_frame.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(self.login_frame, text="🏷️", font=("Arial", 48), bg=BG, fg=AMARELO).pack()
        tk.Label(self.login_frame, text="Leilão Online Distribuído",
                 font=("Arial", 22, "bold"), bg=BG, fg=TEXTO).pack(pady=(0, 4))
        tk.Label(self.login_frame, text="Sistema de Leilões em Tempo Real",
                 font=("Arial", 11), bg=BG, fg=CINZA).pack(pady=(0, 30))

        tk.Label(self.login_frame, text="O teu nome:", font=("Arial", 12), bg=BG, fg=CINZA).pack(anchor="w")
        self.entry_nome = tk.Entry(self.login_frame, font=("Arial", 13), width=30,
                                   bg=BG3, fg=TEXTO, insertbackground="white",
                                   relief="flat", bd=8)
        self.entry_nome.pack(pady=(4, 20))
        self.entry_nome.bind("<Return>", lambda e: self.entrar())
        self.entry_nome.focus()

        tk.Button(self.login_frame, text="  Entrar no Leilão  ",
                  font=("Arial", 12, "bold"), bg=AMARELO, fg=BG,
                  relief="flat", padx=20, pady=10, cursor="hand2",
                  command=self.entrar).pack()

    def entrar(self):
        nome = self.entry_nome.get().strip()
        if not nome:
            messagebox.showwarning("Atenção", "Introduza o seu nome!")
            return
        self.nome = nome
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.sendto(f"ENTRAR:{self.nome}".encode(), self.servidor)
            self.grpc_connect()
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível ligar:\n{e}")
            return
        self.login_frame.destroy()
        self.build_main()
        threading.Thread(target=self.receber_udp, daemon=True).start()
        self.atualizar_leiloes()

    # ─── INTERFACE PRINCIPAL ──────────────────────────────
    def build_main(self):
        # Topo
        topo = tk.Frame(self.root, bg=BG2, pady=12)
        topo.pack(fill="x")
        tk.Label(topo, text="🏷️ Leilão Online Distribuído",
                 font=("Arial", 15, "bold"), bg=BG2, fg=AMARELO).pack(side="left", padx=16)
        tk.Label(topo, text=f"👤 {self.nome}",
                 font=("Arial", 11), bg=BG2, fg=VERDE).pack(side="right", padx=16)

        # Layout principal: esquerda (leilões) + direita (notificações)
        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=10, pady=10)

        # ── Coluna esquerda ──
        esq = tk.Frame(main, bg=BG)
        esq.pack(side="left", fill="both", expand=True, padx=(0, 8))

        # Botões de ação
        btn_frame = tk.Frame(esq, bg=BG)
        btn_frame.pack(fill="x", pady=(0, 8))

        tk.Button(btn_frame, text="➕ Criar Leilão",
                  font=("Arial", 10, "bold"), bg=VERDE, fg=BG,
                  relief="flat", padx=12, pady=6, cursor="hand2",
                  command=self.janela_criar).pack(side="left", padx=(0, 6))

        tk.Button(btn_frame, text="💰 Fazer Lance",
                  font=("Arial", 10, "bold"), bg=AZUL, fg=BG,
                  relief="flat", padx=12, pady=6, cursor="hand2",
                  command=self.janela_lance).pack(side="left", padx=(0, 6))

        tk.Button(btn_frame, text="🔄 Atualizar",
                  font=("Arial", 10), bg=BG3, fg=TEXTO,
                  relief="flat", padx=12, pady=6, cursor="hand2",
                  command=self.atualizar_leiloes).pack(side="left", padx=(0, 6))

        tk.Button(btn_frame, text="🚪 Sair",
                  font=("Arial", 10), bg=VERMELHO, fg=BG,
                  relief="flat", padx=12, pady=6, cursor="hand2",
                  command=self.sair).pack(side="right")

        # Filtros
        filtro_frame = tk.Frame(esq, bg=BG)
        filtro_frame.pack(fill="x", pady=(0, 8))
        tk.Label(filtro_frame, text="Filtrar:", font=("Arial", 10), bg=BG, fg=CINZA).pack(side="left", padx=(0, 6))

        self.filtro_var = tk.StringVar(value="todos")
        for txt, val in [("Todos", "todos"), ("Ativos", "ativos"), ("Encerrados", "encerrados")]:
            tk.Radiobutton(filtro_frame, text=txt, variable=self.filtro_var, value=val,
                           font=("Arial", 10), bg=BG, fg=TEXTO,
                           selectcolor=BG3, activebackground=BG,
                           command=self.atualizar_leiloes).pack(side="left", padx=4)

        # Tabela de leilões
        tk.Label(esq, text="📋 Leilões Disponíveis", font=("Arial", 12, "bold"),
                 bg=BG, fg=TEXTO).pack(anchor="w", pady=(0, 4))

        tabela_frame = tk.Frame(esq, bg=BG)
        tabela_frame.pack(fill="both", expand=True)

        cols = ("ID", "Item", "Lance Atual", "Vencedor", "Estado", "Tempo")
        self.tabela = ttk.Treeview(tabela_frame, columns=cols, show="headings", height=15)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background=BG3, foreground=TEXTO,
                         rowheight=28, fieldbackground=BG3, font=("Arial", 10))
        style.configure("Treeview.Heading", background=BG2, foreground=AZUL,
                         font=("Arial", 10, "bold"))
        style.map("Treeview", background=[("selected", "#45475a")])

        larguras = [70, 180, 120, 140, 90, 80]
        for col, larg in zip(cols, larguras):
            self.tabela.heading(col, text=col)
            self.tabela.column(col, width=larg, anchor="center")

        scroll_y = ttk.Scrollbar(tabela_frame, orient="vertical", command=self.tabela.yview)
        self.tabela.configure(yscrollcommand=scroll_y.set)
        self.tabela.pack(side="left", fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")

        self.tabela.bind("<Double-1>", self.detalhe_leilao)

        # ── Coluna direita (notificações) ──
        dir = tk.Frame(main, bg=BG, width=300)
        dir.pack(side="right", fill="y")
        dir.pack_propagate(False)

        tk.Label(dir, text="📡 Notificações em Tempo Real",
                 font=("Arial", 11, "bold"), bg=BG, fg=TEXTO).pack(anchor="w", pady=(0, 4))

        self.area_notif = scrolledtext.ScrolledText(
            dir, wrap=tk.WORD, state="disabled",
            font=("Consolas", 10), bg=BG2, fg=TEXTO,
            relief="flat", padx=8, pady=8, width=35
        )
        self.area_notif.pack(fill="both", expand=True)
        self.area_notif.tag_config("novo",    foreground=VERDE)
        self.area_notif.tag_config("lance",   foreground=AMARELO)
        self.area_notif.tag_config("encerrado", foreground=VERMELHO)
        self.area_notif.tag_config("aviso",   foreground=LARANJA)
        self.area_notif.tag_config("servidor",foreground=CINZA)

        self.notificar("Sistema iniciado. Bem-vindo!", "servidor")

        # Auto-atualizar a cada 5 segundos
        self.root.after(5000, self.auto_atualizar)

    def auto_atualizar(self):
        self.atualizar_leiloes()
        self.root.after(5000, self.auto_atualizar)

    # ─── NOTIFICAÇÕES ─────────────────────────────────────
    def notificar(self, msg, tag="servidor"):
        from datetime import datetime
        hora = datetime.now().strftime("%H:%M:%S")
        self.area_notif.configure(state="normal")
        self.area_notif.insert("end", f"[{hora}] {msg}\n", tag)
        self.area_notif.configure(state="disabled")
        self.area_notif.see("end")

    def receber_udp(self):
        while True:
            try:
                dados, _ = self.sock.recvfrom(4096)
                msg = dados.decode("utf-8")
                if "NOVO LEILÃO" in msg:
                    tag = "novo"
                elif "LANCE" in msg:
                    tag = "lance"
                elif "ENCERRADO" in msg or "Vencedor" in msg:
                    tag = "encerrado"
                elif "⏰" in msg:
                    tag = "aviso"
                else:
                    tag = "servidor"
                self.root.after(0, self.notificar, msg, tag)
                self.root.after(0, self.atualizar_leiloes)
            except:
                break

    # ─── TABELA DE LEILÕES ────────────────────────────────
    def atualizar_leiloes(self):
        try:
            filtro = self.filtro_var.get() if hasattr(self, 'filtro_var') else "todos"
            resposta = self.stub.ListarLeiloes(leilao_pb2.PedidoListar(filtro=filtro))
            for row in self.tabela.get_children():
                self.tabela.delete(row)
            for item in resposta.itens:
                estado_emoji = "🟢" if item.estado == "ativo" else "🔴"
                vencedor = item.vencedor or "—"
                tempo = f"{item.duracao_seg}s" if item.estado == "ativo" else "—"
                tag = "ativo" if item.estado == "ativo" else "encerrado"
                self.tabela.insert("", "end", values=(
                    item.id,
                    item.nome[:25],
                    f"{item.lance_atual:.2f} Kz",
                    vencedor[:18],
                    f"{estado_emoji} {item.estado}",
                    tempo
                ), tags=(tag,))
            self.tabela.tag_configure("ativo",     background="#1e3a2e")
            self.tabela.tag_configure("encerrado", background="#3a1e1e")
        except Exception as e:
            pass

    # ─── CRIAR LEILÃO ─────────────────────────────────────
    def janela_criar(self):
        win = tk.Toplevel(self.root)
        win.title("➕ Criar Novo Leilão")
        win.geometry("420x380")
        win.configure(bg=BG)
        win.resizable(False, False)

        tk.Label(win, text="➕ Criar Novo Leilão", font=("Arial", 14, "bold"),
                 bg=BG, fg=AMARELO).pack(pady=(16, 12))

        campos = [
            ("Nome do item:", ""),
            ("Descrição:", ""),
            ("Preço mínimo (Kz):", "100"),
            ("Duração (segundos):", "60"),
        ]
        entradas = []
        for label, default in campos:
            tk.Label(win, text=label, font=("Arial", 10), bg=BG, fg=CINZA).pack(anchor="w", padx=20)
            e = tk.Entry(win, font=("Arial", 11), width=36, bg=BG3, fg=TEXTO,
                         insertbackground="white", relief="flat", bd=6)
            e.insert(0, default)
            e.pack(padx=20, pady=(2, 8))
            entradas.append(e)

        def criar():
            nome, desc, preco, dur = [e.get().strip() for e in entradas]
            if not nome:
                messagebox.showwarning("Atenção", "Introduza o nome do item!", parent=win)
                return
            try:
                preco_f = float(preco)
                dur_i   = int(dur)
            except:
                messagebox.showerror("Erro", "Preço e duração devem ser números!", parent=win)
                return
            try:
                resp = self.stub.CriarLeilao(leilao_pb2.PedidoCriarLeilao(
                    nome=nome, descricao=desc, preco_min=preco_f,
                    duracao_seg=dur_i, criador=self.nome
                ))
                if resp.sucesso:
                    messagebox.showinfo("✅ Sucesso", f"Leilão criado!\nID: {resp.item_id}", parent=win)
                    win.destroy()
                    self.atualizar_leiloes()
                else:
                    messagebox.showerror("Erro", resp.mensagem, parent=win)
            except Exception as e:
                messagebox.showerror("Erro", str(e), parent=win)

        tk.Button(win, text="  Criar Leilão  ", font=("Arial", 11, "bold"),
                  bg=VERDE, fg=BG, relief="flat", padx=16, pady=8,
                  cursor="hand2", command=criar).pack(pady=8)

    # ─── FAZER LANCE ──────────────────────────────────────
    def janela_lance(self):
        selecionado = self.tabela.selection()
        item_id_pre = ""
        if selecionado:
            valores = self.tabela.item(selecionado[0])["values"]
            item_id_pre = valores[0] if valores else ""

        win = tk.Toplevel(self.root)
        win.title("💰 Fazer Lance")
        win.geometry("380x260")
        win.configure(bg=BG)
        win.resizable(False, False)

        tk.Label(win, text="💰 Fazer Lance", font=("Arial", 14, "bold"),
                 bg=BG, fg=AZUL).pack(pady=(16, 12))

        tk.Label(win, text="ID do Leilão:", font=("Arial", 10), bg=BG, fg=CINZA).pack(anchor="w", padx=20)
        e_id = tk.Entry(win, font=("Arial", 11), width=32, bg=BG3, fg=TEXTO,
                        insertbackground="white", relief="flat", bd=6)
        e_id.insert(0, item_id_pre)
        e_id.pack(padx=20, pady=(2, 10))

        tk.Label(win, text="Valor do Lance (Kz):", font=("Arial", 10), bg=BG, fg=CINZA).pack(anchor="w", padx=20)
        e_valor = tk.Entry(win, font=("Arial", 11), width=32, bg=BG3, fg=TEXTO,
                           insertbackground="white", relief="flat", bd=6)
        e_valor.pack(padx=20, pady=(2, 16))
        e_valor.focus()

        def lance():
            item_id = e_id.get().strip().upper()
            valor_s = e_valor.get().strip()
            if not item_id or not valor_s:
                messagebox.showwarning("Atenção", "Preencha todos os campos!", parent=win)
                return
            try:
                valor = float(valor_s)
            except:
                messagebox.showerror("Erro", "Valor inválido!", parent=win)
                return
            try:
                resp = self.stub.FazerLance(leilao_pb2.PedidoLance(
                    item_id=item_id, utilizador=self.nome, valor=valor
                ))
                if resp.sucesso:
                    messagebox.showinfo("✅ Lance Aceite", f"Lance de {valor:.2f} Kz aceite!\nLance atual: {resp.novo_valor:.2f} Kz", parent=win)
                    win.destroy()
                    self.atualizar_leiloes()
                else:
                    messagebox.showerror("❌ Lance Recusado", resp.mensagem, parent=win)
            except Exception as e:
                messagebox.showerror("Erro", str(e), parent=win)

        e_valor.bind("<Return>", lambda e: lance())
        tk.Button(win, text="  Confirmar Lance  ", font=("Arial", 11, "bold"),
                  bg=AZUL, fg=BG, relief="flat", padx=16, pady=8,
                  cursor="hand2", command=lance).pack()

    # ─── DETALHE LEILÃO (duplo clique) ────────────────────
    def detalhe_leilao(self, event):
        selecionado = self.tabela.selection()
        if not selecionado:
            return
        valores = self.tabela.item(selecionado[0])["values"]
        item_id = valores[0]

        try:
            resp = self.stub.ObterLeilao(leilao_pb2.PedidoItem(item_id=item_id))
            item = resp.item
        except Exception as e:
            messagebox.showerror("Erro", str(e))
            return

        win = tk.Toplevel(self.root)
        win.title(f"Detalhe — {item.nome}")
        win.geometry("400x320")
        win.configure(bg=BG)

        tk.Label(win, text=f"🏷️ {item.nome}", font=("Arial", 15, "bold"),
                 bg=BG, fg=AMARELO).pack(pady=(16, 4))
        tk.Label(win, text=item.descricao or "Sem descrição",
                 font=("Arial", 11), bg=BG, fg=CINZA).pack(pady=(0, 12))

        for label, valor in [
            ("ID:", item.id),
            ("Preço mínimo:", f"{item.preco_min:.2f} Kz"),
            ("Lance atual:", f"{item.lance_atual:.2f} Kz"),
            ("Vencedor atual:", item.vencedor or "Sem lances"),
            ("Estado:", item.estado.upper()),
            ("Tempo restante:", f"{item.duracao_seg}s" if item.estado == "ativo" else "Encerrado"),
            ("Criador:", item.criador),
        ]:
            row = tk.Frame(win, bg=BG)
            row.pack(fill="x", padx=24, pady=2)
            tk.Label(row, text=label, font=("Arial", 10, "bold"), bg=BG, fg=CINZA, width=16, anchor="w").pack(side="left")
            cor = VERDE if item.estado == "ativo" else VERMELHO if label == "Estado:" else TEXTO
            tk.Label(row, text=valor, font=("Arial", 10), bg=BG, fg=cor, anchor="w").pack(side="left")

        if item.estado == "ativo":
            tk.Button(win, text="💰 Fazer Lance", font=("Arial", 11, "bold"),
                      bg=AZUL, fg=BG, relief="flat", padx=16, pady=6,
                      cursor="hand2", command=lambda: [win.destroy(), self.janela_lance()]).pack(pady=12)

    # ─── SAIR ─────────────────────────────────────────────
    def sair(self):
        if self.sock:
            try:
                self.sock.sendto("SAIR".encode(), self.servidor)
                self.sock.close()
            except:
                pass
        self.root.destroy()

# ─── Main ─────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app = LeilaoApp(root)
    root.protocol("WM_DELETE_WINDOW", app.sair)
    root.mainloop()
