# 🥖 Padaria Café em Família — Sistema de Gestão

Sistema web de gestão para padaria que controla **pedidos** (quantos entraram e quantos saíram) e **estoque** (entradas e saídas de produtos), com um painel de indicadores e gráficos.

Projeto acadêmico do curso de Sistemas de Informação (UNINASSAU).

> 🔗 **Demonstração online:** _cole aqui o link do app (`https://...streamlit.app`)_

---

## ✨ Funcionalidades

### 📊 Painel
- Indicadores: pedidos recebidos hoje, entregues hoje, em aberto e faturamento
- Pedidos recebidos x entregues por dia
- Entradas x saídas de estoque por dia
- Pedidos por status (gráfico de rosca) e últimos pedidos
- Ranking dos produtos mais vendidos
- Estoque atual por produto, com alerta de estoque baixo

### 🍞 Produtos
- Cadastro com nome, preço, estoque inicial e estoque mínimo
- Catálogo em cartões, com ícone automático pelo nome do produto
- Impede produtos com nome repetido

### 🧾 Novo pedido
- Cliente, telefone e quantidade de cada item
- Total calculado em tempo real
- Reaproveita clientes já cadastrados

### 📦 Pedidos
- Quadro por colunas: recebido → em produção → pronto → entregue
- Tabela completa com total por pedido
- Atualização de status (também permite cancelar)

### 🏬 Estoque
- Quantidade atual de cada produto, com barra de nível
- Registro de entradas (produção ou compra)
- Histórico de movimentações com data, tipo, quantidade e origem

---

## 📏 Regras de negócio
1. Ao marcar um pedido como **entregue**, o sistema dá baixa automática no estoque e registra a saída no histórico.
2. Um pedido entregue **não pode mudar de status** (evita baixa duplicada).
3. Pedidos cancelados não alteram o estoque.
4. O **faturamento** soma apenas pedidos entregues.
5. O **estoque inicial** informado no cadastro entra no histórico como uma movimentação de entrada.
6. Há alerta de **estoque baixo** quando o estoque atual é menor ou igual ao mínimo.

---

## 🛠️ Tecnologias

| Tecnologia | Uso |
|---|---|
| Python | Lógica do sistema |
| Streamlit | Interface web |
| SQLite | Banco de dados (arquivo `padaria.db`, criado automaticamente) |
| Pandas | Leitura e organização dos dados |
| Altair | Gráficos |
| HTML e CSS | Visual personalizado (cartões, quadro de pedidos, animações) |

---

## 🗄️ Modelo de dados

- `produtos` — id, nome, preço, estoque atual, estoque mínimo
- `clientes` — id, nome, telefone
- `pedidos` — id, cliente, data, status
- `itens_pedido` — pedido, produto, quantidade, preço unitário
- `movimentacao_estoque` — produto, tipo (entrada ou saída), quantidade, data, origem

---

## 🚀 Como executar

Requisito: Python 3.10 ou superior.

```bash
# 1. Clonar o repositório
git clone https://github.com/odenirs/padaria.git
cd padaria

# 2. Instalar as dependências
pip install -r requirements.txt

# 3. Rodar o sistema
py -m streamlit run app.py
```

> No Windows, use `py -m streamlit run app.py`. Em Linux ou macOS: `python3 -m streamlit run app.py`.

O sistema abre no navegador em `http://localhost:8501`. O banco `padaria.db` é criado automaticamente na primeira execução.

---

## 📁 Estrutura

```
padaria/
├── app.py             # Aplicação completa (banco, regras e interface)
├── requirements.txt   # Dependências
├── .gitignore         # Ignora o banco local e arquivos temporários
└── README.md
```

O arquivo `padaria.db` não é versionado: cada pessoa trabalha com seu próprio banco local.

---

## 🤝 Como colaborar

```bash
git pull                      # antes de começar
# ... faça suas alterações ...
git add .
git commit -m "descrição do que mudou"
git push
```

Como o código está concentrado em um único arquivo, combinem quem edita cada parte para evitar conflitos.

---

## ⚠️ Limitações e melhorias futuras

**Limitações atuais**
- Banco local, sem acesso simultâneo de vários usuários
- Sem login ou controle de perfis
- Não é possível editar ou excluir produtos e pedidos
- Não impede entregar um pedido sem estoque suficiente
- Na hospedagem gratuita (Streamlit Community Cloud) os dados do SQLite podem ser perdidos quando o app reinicia

**Ideias de evolução**
- Login e perfis de acesso
- Edição e exclusão de produtos e pedidos
- Validação de estoque antes da entrega
- Exportação de relatórios para Excel
- Banco de dados online (PostgreSQL ou similar)
- Integração com Power BI

---

## 👥 Autor

- Odenir de vasconcelos — [GitHub](https://github.com/odenirs) · [LinkedIn](https://www.linkedin.com/in/SEU-USUARIO) · [E-mail](https://mail.google.com/mail/?view=cm&to=odenirsoarestech@gmail.com)