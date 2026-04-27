import socket
import threading
import grpc
import time
import uuid
import os
import sys
from concurrent import futures
from datetime import datetime

# Adicionar path para imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import leilao_pb2
import leilao_pb2_grpc

# ─── Configurações ────────────────────────────────────────
HOST_UDP   = "0.0.0.0"
PORTA_UDP  = 9100
PORTA_GRPC = 50052

# ─── Estado Global ────────────────────────────────────────
leiloes    = {}   # id -> dict com info do leilão
clientes   = {}   # addr -> nome
lock       = threading.Lock()

sock_udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock_udp.bind((HOST_UDP, PORTA_UDP))

# ─── Broadcast UDP ────────────────────────────────────────
def broadcast(mensagem):
    with lock:
        mortos = []
        for addr in clientes:
            try:
                sock_udp.sendto(mensagem.encode("utf-8"), addr)
            except:
                mortos.append(addr)
        for addr in mortos:
            del clientes[addr]

# ─── Timer de leilão ──────────────────────────────────────
def temporizador_leilao(item_id):
    leilao = leiloes.get(item_id)
    if not leilao:
        return

    duracao = leilao["duracao_seg"]
    inicio  = leilao["inicio"]

    while True:
        time.sleep(1)
        agora   = time.time()
        restante = int(duracao - (agora - inicio))

        if restante <= 0:
            with lock:
                if leiloes.get(item_id, {}).get("estado") == "ativo":
                    leiloes[item_id]["estado"] = "encerrado"
                    nome = leiloes[item_id]["nome"]
                    vencedor = leiloes[item_id]["vencedor"] or "Sem lances"
                    valor = leiloes[item_id]["lance_atual"]

            if vencedor == "Sem lances":
                broadcast(f"🔔 LEILÃO ENCERRADO: '{nome}' — Sem vencedor (sem lances)")
            else:
                broadcast(f"🏆 LEILÃO ENCERRADO: '{nome}' — Vencedor: {vencedor} com {valor:.2f} Kz")
            break

        # Avisos nos últimos 30, 10, 5 segundos
        if restante in [30, 10, 5]:
            nome = leiloes[item_id]["nome"]
            broadcast(f"⏰ '{nome}' encerra em {restante} segundos!")

# ─── Servidor UDP ─────────────────────────────────────────
def servidor_udp():
    print(f"✅ Servidor UDP a escutar em {HOST_UDP}:{PORTA_UDP}")
    while True:
        try:
            dados, addr = sock_udp.recvfrom(4096)
            msg = dados.decode("utf-8")

            if msg.startswith("ENTRAR:"):
                nome = msg.split(":", 1)[1].strip()
                with lock:
                    clientes[addr] = nome
                broadcast(f"[SERVIDOR] {nome} entrou no sistema de leilões!")
                sock_udp.sendto(f"✅ Bem-vindo ao Leilão Online, {nome}!".encode(), addr)

            elif msg == "SAIR":
                with lock:
                    nome = clientes.pop(addr, "Utilizador")
                broadcast(f"[SERVIDOR] {nome} saiu.")

        except Exception as e:
            print(f"Erro UDP: {e}")

# ─── Serviço gRPC ─────────────────────────────────────────
class LeilaoServicer(leilao_pb2_grpc.LeilaoServiceServicer):

    def CriarLeilao(self, request, context):
        item_id = str(uuid.uuid4())[:8].upper()
        with lock:
            leiloes[item_id] = {
                "id":          item_id,
                "nome":        request.nome,
                "descricao":   request.descricao,
                "preco_min":   request.preco_min,
                "lance_atual": request.preco_min,
                "vencedor":    "",
                "estado":      "ativo",
                "duracao_seg": request.duracao_seg,
                "inicio":      time.time(),
                "criador":     request.criador,
                "historico":   []
            }

        # Iniciar temporizador
        t = threading.Thread(target=temporizador_leilao, args=(item_id,), daemon=True)
        t.start()

        broadcast(f"🆕 NOVO LEILÃO: '{request.nome}' | Lance mínimo: {request.preco_min:.2f} Kz | Duração: {request.duracao_seg}s | ID: {item_id}")
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Leilão criado: {request.nome} (ID: {item_id})")

        return leilao_pb2.RespostaCriar(sucesso=True, item_id=item_id, mensagem=f"Leilão criado com ID: {item_id}")

    def FazerLance(self, request, context):
        with lock:
            leilao = leiloes.get(request.item_id)

            if not leilao:
                return leilao_pb2.RespostaLance(sucesso=False, mensagem="Leilão não encontrado.", novo_valor=0)

            if leilao["estado"] != "ativo":
                return leilao_pb2.RespostaLance(sucesso=False, mensagem="Este leilão já foi encerrado.", novo_valor=leilao["lance_atual"])

            if request.valor <= leilao["lance_atual"]:
                return leilao_pb2.RespostaLance(
                    sucesso=False,
                    mensagem=f"Lance insuficiente. Lance atual: {leilao['lance_atual']:.2f} Kz",
                    novo_valor=leilao["lance_atual"]
                )

            leilao["lance_atual"] = request.valor
            leilao["vencedor"]    = request.utilizador
            leilao["historico"].append({
                "utilizador": request.utilizador,
                "valor":      request.valor,
                "hora":       datetime.now().strftime("%H:%M:%S")
            })

        broadcast(f"💰 NOVO LANCE: '{leilao['nome']}' — {request.utilizador} lançou {request.valor:.2f} Kz | ID: {request.item_id}")
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Lance: {request.utilizador} → {request.valor:.2f} Kz no leilão {request.item_id}")

        return leilao_pb2.RespostaLance(sucesso=True, mensagem="Lance aceite!", novo_valor=request.valor)

    def ListarLeiloes(self, request, context):
        with lock:
            itens = []
            for l in leiloes.values():
                if request.filtro == "ativos" and l["estado"] != "ativo":
                    continue
                if request.filtro == "encerrados" and l["estado"] != "encerrado":
                    continue

                restante = max(0, int(l["duracao_seg"] - (time.time() - l["inicio"])))
                itens.append(leilao_pb2.Item(
                    id=l["id"],
                    nome=l["nome"],
                    descricao=l["descricao"],
                    preco_min=l["preco_min"],
                    lance_atual=l["lance_atual"],
                    vencedor=l["vencedor"],
                    estado=l["estado"],
                    duracao_seg=restante,
                    criador=l["criador"]
                ))
        return leilao_pb2.RespostaLeiloes(itens=itens)

    def ObterLeilao(self, request, context):
        with lock:
            l = leiloes.get(request.item_id)
            if not l:
                return leilao_pb2.RespostaItem()
            restante = max(0, int(l["duracao_seg"] - (time.time() - l["inicio"])))
            item = leilao_pb2.Item(
                id=l["id"],
                nome=l["nome"],
                descricao=l["descricao"],
                preco_min=l["preco_min"],
                lance_atual=l["lance_atual"],
                vencedor=l["vencedor"],
                estado=l["estado"],
                duracao_seg=restante,
                criador=l["criador"]
            )
        return leilao_pb2.RespostaItem(item=item)

# ─── Iniciar Servidor gRPC ────────────────────────────────
def servidor_grpc():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    leilao_pb2_grpc.add_LeilaoServiceServicer_to_server(LeilaoServicer(), server)
    server.add_insecure_port(f"0.0.0.0:{PORTA_GRPC}")
    server.start()
    print(f"✅ Servidor gRPC a escutar em 0.0.0.0:{PORTA_GRPC}")
    server.wait_for_termination()

# ─── Main ─────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 50)
    print("  🏷️  SISTEMA DE LEILÃO ONLINE — SERVIDOR")
    print("=" * 50)

    t_udp  = threading.Thread(target=servidor_udp,  daemon=True)
    t_udp.start()

    servidor_grpc()
