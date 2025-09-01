import flet as ft
import json
import os
import requests
import base64

# 🔑 Chaves PagLoop (⚠️ ideal usar variáveis de ambiente)
PAGLOOP_PUBLIC_KEY = "pk_4z8Y_ooHdWPtUv_IPYjyBllgGmPVGjBWxQJNbNdcxYJMXd8b"
PAGLOOP_SECRET_KEY = "sk_RcIPN8o9kAi-FNbOSpDQM2EYcTfaF9os3G1q3X6ZohxXPuSv"
PAGLOOP_API_BASE = "https://api.pagloop.com/v1"

# Arquivos locais
ARQUIVO_USERS = "users.json"
ARQUIVO_PAGAMENTOS = "pagamentos.json"
ARQUIVO_SESSAO = "session.json"


# ---------------- FUNÇÕES AUXILIARES ----------------
def carregar_json(caminho):
    if os.path.exists(caminho):
        with open(caminho, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}
    return {}


def salvar_json(caminho, data):
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def limpar_sessao():
    if os.path.exists(ARQUIVO_SESSAO):
        os.remove(ARQUIVO_SESSAO)


def criar_pix_pagloop(valor: float, user_id: str, user_nome: str = "Usuário App"):
    """Cria Pix real via PagLoop"""
    centavos = int(valor * 100)
    auth = base64.b64encode(f"{PAGLOOP_PUBLIC_KEY}:{PAGLOOP_SECRET_KEY}".encode()).decode()
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}

    payload = {
        "amount": centavos,
        "paymentMethod": "pix",
        "description": f"Pagamento de R${centavos / 100:.2f}",
        "customer": {
            "name": user_nome,
            "email": "teste.pagloop@gmail.com",   # ⚠️ troque por email válido
            "document": {"type": "cpf", "number": "12345678909"}  # ⚠️ CPF válido
        },
        "items": [
            {
                "title": f"Pedido App - R${centavos / 100:.2f}",
                "unitPrice": centavos,
                "quantity": 1,
                "tangible": False
            }
        ]
    }

    response = requests.post(f"{PAGLOOP_API_BASE}/transactions", json=payload, headers=headers)
    data = response.json()

    if not response.ok:
        raise Exception(data.get("message", "Erro desconhecido"))

    return data["pix"]["qrcode"], data["id"]


def verificar_status_pagamento(trans_id: str):
    """Consulta status da transação"""
    auth = base64.b64encode(f"{PAGLOOP_PUBLIC_KEY}:{PAGLOOP_SECRET_KEY}".encode()).decode()
    headers = {"Authorization": f"Basic {auth}", "Content-Type": "application/json"}

    response = requests.get(f"{PAGLOOP_API_BASE}/transactions/{trans_id}", headers=headers)
    data = response.json()

    if response.ok:
        return data.get("status", "desconhecido")
    return "erro"


# ---------------- APP PRINCIPAL ----------------
def main(page: ft.Page):
    page.title = "App com Login + Pix PagLoop"
    page.window_width = 400
    page.window_height = 700

    USERS = carregar_json(ARQUIVO_USERS)
    PAGAMENTOS = carregar_json(ARQUIVO_PAGAMENTOS)
    SESSAO = carregar_json(ARQUIVO_SESSAO)

    feedback = ft.Text("", color="red")
    container = ft.Container(expand=True)

    email = ft.TextField(label="E-mail", width=300)
    senha = ft.TextField(label="Senha", width=300, password=True, can_reveal_password=True)
    nome = ft.TextField(label="Nome", width=300)

    conteudo_pagina = ft.Column(expand=True)
    menu_visivel = ft.Ref[ft.Container]()

    # ---------------- TELAS ----------------
    def login_view():
        return ft.Column(
            [
                ft.Text("Login", size=30, weight="bold"),
                email,
                senha,
                ft.ElevatedButton("Entrar", on_click=do_login),
                ft.TextButton("Não tem conta? Cadastrar", on_click=lambda e: show_signup()),
                feedback
            ],
            alignment="center",
            horizontal_alignment="center",
            expand=True
        )

    def signup_view():
        return ft.Column(
            [
                ft.Text("Cadastro", size=30, weight="bold"),
                nome,
                email,
                senha,
                ft.ElevatedButton("Criar conta", on_click=do_signup),
                ft.TextButton("Já tem conta? Login", on_click=lambda e: show_login()),
                feedback
            ],
            alignment="center",
            horizontal_alignment="center",
            expand=True
        )

    def atualizar_pagina(opcao, user_nome, user_email):
        conteudo_pagina.controls.clear()

        if opcao == "Início":
            conteudo_pagina.controls.append(ft.Text("🏠 Histórico de Pagamentos", size=22, weight="bold"))
            for trans_id, dados in PAGAMENTOS.items():
                status = verificar_status_pagamento(trans_id)
                conteudo_pagina.controls.append(
                    ft.Text(f"💳 {dados['descricao']} | Status: {status}")
                )

        elif opcao == "Configurações":
            conteudo_pagina.controls.append(
                ft.Column([
                    ft.Text("⚙️ Configurações", size=22, weight="bold"),
                    ft.Text(f"Nome: {user_nome}"),
                    ft.Text(f"E-mail: {user_email}")
                ], spacing=10)
            )

        elif opcao == "Gerar Pix":
            valor = ft.TextField(label="Valor (R$)", width=200)
            resultado = ft.Text("")
            qr_preview = ft.Image(src="", width=250, height=250, visible=False)
            copiar_btn = ft.ElevatedButton("📋 Copiar Pix", visible=False)

            def gerar_pagamento(e):
                try:
                    v = float(valor.value.replace(",", "."))
                    if v < 5:
                        resultado.value = "⚠️ Valor mínimo R$5,00"
                        page.update()
                        return

                    qrcode_str, trans_id = criar_pix_pagloop(v, user_email, user_nome)

                    resultado.value = f"✅ Pix gerado!\n\n🔢 Copia e Cola:\n{qrcode_str}\n\nID: {trans_id}"
                    qr_preview.src = f"https://api.qrserver.com/v1/create-qr-code/?size=250x250&data={qrcode_str}"
                    qr_preview.visible = True

                    # botão copiar Pix com feedback
                    def copiar_pix(e):
                        page.set_clipboard(qrcode_str)
                        page.snack_bar = ft.SnackBar(ft.Text("✅ Pix copiado!"))
                        page.snack_bar.open = True
                        page.update()

                    copiar_btn.visible = True
                    copiar_btn.on_click = copiar_pix

                    # salvar transação
                    PAGAMENTOS[trans_id] = {
                        "descricao": f"Pagamento de R${v:.2f}",
                        "valor": v,
                        "usuario": user_nome
                    }
                    salvar_json(ARQUIVO_PAGAMENTOS, PAGAMENTOS)

                except Exception as ex:
                    resultado.value = f"❌ Erro: {ex}"
                page.update()

            conteudo_pagina.controls.append(
                ft.Column([
                    ft.Text("💳 Gerar Pix", size=22, weight="bold"),
                    valor,
                    ft.ElevatedButton("Gerar", on_click=gerar_pagamento),
                    resultado,
                    qr_preview,
                    copiar_btn
                ], spacing=10)
            )

        elif opcao == "Logout":
            limpar_sessao()
            show_login()
            return

        menu_visivel.current.visible = False
        page.update()

    def dashboard_view(user_nome, user_email):
        header = ft.Row(
            [
                ft.TextButton("≡", on_click=lambda e: toggle_menu()),
                ft.Text("Dashboard", size=20, weight="bold")
            ],
            alignment="start",
        )

        menu = ft.Container(
            ref=menu_visivel,
            width=200,
            bgcolor="#f0f0f0",
            padding=10,
            visible=False,
            content=ft.Column([
                ft.TextButton("🏠 Início", on_click=lambda e: atualizar_pagina("Início", user_nome, user_email)),
                ft.TextButton("⚙️ Configurações", on_click=lambda e: atualizar_pagina("Configurações", user_nome, user_email)),
                ft.TextButton("💳 Gerar Pix", on_click=lambda e: atualizar_pagina("Gerar Pix", user_nome, user_email)),
                ft.TextButton("🚪 Logout", on_click=lambda e: atualizar_pagina("Logout", user_nome, user_email)),
            ], alignment="start")
        )

        return ft.Column(
            [
                header,
                ft.Row(
                    [
                        menu,
                        ft.VerticalDivider(width=1),
                        ft.Container(conteudo_pagina, expand=True, padding=20),
                    ],
                    expand=True
                )
            ],
            expand=True
        )

    # ---------------- FUNÇÕES ----------------
    def toggle_menu():
        menu_visivel.current.visible = not menu_visivel.current.visible
        page.update()

    def do_login(e):
        user = USERS.get(email.value)
        if user and user["senha"] == senha.value:
            feedback.value = ""
            salvar_json(ARQUIVO_SESSAO, {"email": email.value})  # salva sessão
            show_dashboard(user["nome"], email.value)
        else:
            feedback.value = "E-mail ou senha inválidos!"
        page.update()

    def do_signup(e):
        if email.value in USERS:
            feedback.value = "E-mail já cadastrado!"
        else:
            USERS[email.value] = {"nome": nome.value, "senha": senha.value}
            salvar_json(ARQUIVO_USERS, USERS)
            feedback.value = "Conta criada com sucesso! Faça login."
            show_login()
        page.update()

    def show_login():
        container.content = login_view()
        page.update()

    def show_signup():
        container.content = signup_view()
        page.update()

    def show_dashboard(user_nome, user_email):
        container.content = dashboard_view(user_nome, user_email)
        page.update()

    # ---------------- START ----------------
    if "email" in SESSAO and SESSAO["email"] in USERS:
        user_email = SESSAO["email"]
        user_nome = USERS[user_email]["nome"]
        show_dashboard(user_nome, user_email)
    else:
        show_login()

    page.add(container)


ft.app(target=main)
