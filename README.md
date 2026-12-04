# 🏢 Residencial Ilha de Capri - Sistema de Reservas

Este é um sistema web minimalista e funcional desenvolvido para a gestão de reservas da **Área Gourmet** do Residencial Ilha de Capri. O projeto foi desenhado com foco total na experiência do usuário via smartphone, facilitando o acesso através de links compartilhados no WhatsApp.

---

## 🚀 Funcionalidades

### 👤 Para os Condôminos
- **Cadastro Simples:** Registro através de e-mail pessoal, nome, sobrenome, WhatsApp e unidade (escolhida de uma lista com as 32 unidades).
- **Reserva Inteligente:** Calendário que não aceita datas passadas e avisa na hora se a data for domingo; horários escolhidos numa lista de meia em meia hora (sem digitar).
- **Regras Automáticas:** O sistema impede reservas aos domingos e fora do horário permitido (08h às 22h - Lei do Silêncio).
- **Minhas reservas:** No topo da página inicial, as reservas da sua unidade com os botões "Editar" e "Cancelar" (reservas feitas pelo síndico para a unidade aparecem com o aviso "Feita pelo síndico").
- **Avisar no WhatsApp:** Depois de reservar, um botão abre o WhatsApp com a mensagem pronta; você escolhe para quem enviar (síndico, grupo etc.).
- **Dashboard Público:** Visualização em tempo real das datas ocupadas e horários, com o dia da semana (ex.: "Sábado, 13/12").
- **Fácil de ler:** Letras grandes, botões com texto e mensagens verdes (sucesso) ou vermelhas (erro), pensando também nos moradores mais idosos.

### 🔐 Para o Administrador
- **Painel de Controle:** Visualização de todos os moradores cadastrados.
- **Gestão de Moradores:** Editar dados de qualquer morador ou excluí-los se necessário.
- **Gestão de Reservas:** Criar, editar ou excluir reservas de qualquer unidade. Ao reservar, o admin escolhe a unidade (o padrão é a dele) — útil para ajudar moradores que não conseguem usar o sistema.
- **Sistema de Bloqueio:** Botão para bloquear usuários inadimplentes, impedindo-os de realizar novas reservas até a regularização com o síndico.
- **Resumo do mês:** Total de reservas, reservas por unidade e lista do mês, com navegação entre meses.
- **WhatsApp Direto:** Link integrado para iniciar conversas com os moradores com apenas um clique.

---

## 🛠️ Tecnologias Utilizadas

- **Linguagem:** [Python](https://www.python.org/) (Flask)
- **Banco de Dados:** [Supabase](https://supabase.com/) (PostgreSQL)
- **Autenticação:** Supabase Auth
- **Frontend:** HTML5, [Tailwind CSS](https://tailwindcss.com/) (Mobile-First)
- **Hospedagem:** [Vercel](https://vercel.com/)
- **Integração:** Links diretos do WhatsApp (`wa.me`) — sem uso de API oficial

---

## 📏 Regras de Negócio Implementadas

1. **Horário de Funcionamento:** Reservas permitidas apenas das 08:00 às 22:00.
2. **Dias Permitidos:** De segunda a sábado. Domingos são bloqueados para manutenção/limpeza.
3. **Conflito de Horário:** O sistema impede automaticamente duas reservas no mesmo intervalo de tempo.
4. **Regra dos 15 dias (sábados):** Cada unidade pode ter apenas um sábado reservado a cada 15 dias. Reservas em dias de semana não têm essa restrição. Reservas feitas pelo admin para uma unidade também contam; reservas excluídas não contam.
5. **Horário de Brasília:** Datas e "hoje" usam o fuso `America/Sao_Paulo` (o servidor da Vercel roda em UTC).
6. **Segurança (RLS):** Tabelas protegidas por *Row Level Security* no banco de dados, garantindo que um morador não altere dados de outro.
7. **Privacidade:** O Dashboard oculta reservas que já passaram, mantendo a tela inicial sempre limpa e atualizada.

---

## 📦 Como configurar o ambiente

### 1. Requisitos
- Conta no GitHub.
- Conta no Supabase.
- Conta na Vercel.

### 2. Variáveis de Ambiente
No ambiente local (arquivo `.env`) ou na Vercel, configure as seguintes chaves:
- `SUPABASE_URL`: URL do seu projeto Supabase.
- `SUPABASE_KEY`: Chave `anon public` do seu projeto.
- `FLASK_SECRET_KEY`: Uma senha aleatória para proteger as sessões do site.

### 3. Estrutura de Pastas
```text
├── api/
│   └── index.py        # Lógica principal do servidor
├── templates/          # Arquivos HTML (Frontend)
├── tests/              # Testes automatizados (pytest)
├── requirements.txt    # Dependências do Python
├── requirements-dev.txt # Dependências de desenvolvimento (pytest)
├── vercel.json         # Configuração de deploy da Vercel
├── .gitignore          # Arquivos ignorados pelo Git (.env)
├── README.md           # Este arquivo (visão geral)
└── CONTEXTO.md         # Contexto técnico completo
```

### 4. Testes
Os testes não acessam o Supabase (usam credenciais falsas):
```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

---

## 📄 Licença
Este projeto foi desenvolvido para fins não lucrativos e de uso exclusivo do condomínio **Residencial Ilha de Capri**.

---

### 👨‍💻 Autor
Desenvolvido para organizar e facilitar a convivência entre os condôminos.

---

## 📚 Documentação adicional

- [CONTEXTO.md](./CONTEXTO.md) — contexto técnico completo, decisões,
  histórico de correções, bugs conhecidos e processo de desenvolvimento.
- [README.md](./README.md) — este arquivo (visão geral).

---

### Última atualização

**10/10/2026** — [ver contexto completo](./CONTEXTO.md)