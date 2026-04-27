# 🏷️ Sistema de Leilão Online Distribuído
**Grupo 3** | Disciplina: Sistemas Distribuídos

## 👥 Elementos do Grupo
- Eugênio Doroteia
- Lucineide Sande
- Amiro Kathesa

---

## 📋 Descrição
Sistema de leilão online distribuído com comunicação em tempo real via **Sockets UDP** e operações confiáveis via **gRPC**. Interface gráfica desenvolvida em **Tkinter**.

---

## 🏗️ Arquitetura
```
leilao-online/
├── proto/
│   └── leilao.proto          # Definição do serviço gRPC
├── servidor/
│   ├── servidor.py           # Servidor UDP + gRPC
│   ├── leilao_pb2.py         # Gerado automaticamente
│   ├── leilao_pb2_grpc.py    # Gerado automaticamente
│   └── requirements.txt
└── cliente/
    ├── cliente_gui.py        # Interface gráfica
    ├── leilao_pb2.py         # Gerado automaticamente
    ├── leilao_pb2_grpc.py    # Gerado automaticamente
    └── requirements.txt
```

---

## ⚙️ Instalação

### 1. Instalar dependências
```powershell
py -3.12 -m pip install -r cliente/requirements.txt
py -3.12 -m pip install -r servidor/requirements.txt
```

### 2. Gerar ficheiros gRPC
```powershell
py -3.12 -m grpc_tools.protoc -I proto --python_out=servidor --grpc_python_out=servidor proto/leilao.proto
py -3.12 -m grpc_tools.protoc -I proto --python_out=cliente --grpc_python_out=cliente proto/leilao.proto
```

---

## 🚀 Executar o Projeto

### Terminal 1 — Servidor
```powershell
$env:SERVIDOR_HOST="localhost"
py -3.12 servidor/servidor.py
```

### Terminal 2, 3, ... — Clientes
```powershell
$env:SERVIDOR_HOST="localhost"
py -3.12 cliente/cliente_gui.py
```

---

## 🎯 Funcionalidades
- ➕ **Criar leilões** com nome, descrição, preço mínimo e duração
- 💰 **Fazer lances** em tempo real
- 📋 **Listar leilões** ativos, encerrados ou todos
- 📡 **Notificações em tempo real** via UDP (novos lances, leilões encerrados, contagem regressiva)
- 🔍 **Detalhe do leilão** com duplo clique na tabela
- ⏰ **Timer automático** — leilão encerra automaticamente

---

## 🔌 Portas Utilizadas
| Protocolo | Porta | Uso |
|-----------|-------|-----|
| UDP       | 9100  | Notificações em tempo real |
| gRPC/TCP  | 50052 | Criar leilões, lances, consultas |
