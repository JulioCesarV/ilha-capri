# 📋 Contexto do Projeto — Sistema de Reservas Ilha de Capri

Documento de transferência e contexto para desenvolvedores, mantenedores
e para o próprio autor no futuro. **Não contém informações sensíveis.**

---

## 🏢 Sobre o condomínio

- **Nome**: Residencial Ilha de Capri
- **Total de unidades**: 32
- **Área gerenciada pelo sistema**: Área Gourmet
- **Finalidade do sistema**: gestão de reservas da área gourmet, acessível
  por links compartilhados no WhatsApp, com foco em uso mobile.

---

## 👨‍💻 Sobre o autor

- **GitHub**: [JulioCesarV](https://github.com/JulioCesarV)
- **Repositório**: [JulioCesarV/ilha-capri](https://github.com/JulioCesarV/ilha-capri)
- **Papel**: desenvolvedor voluntário e único mantenedor do código

---

## 🛠️ Stack técnica

| Camada | Tecnologia |
|--------|-----------|
| Backend | Python 3.12 (Flask) |
| Banco de dados | Supabase (PostgreSQL + Auth) |
| Frontend | HTML5 + Tailwind CSS (via CDN, mobile-first) |
| Hospedagem | Vercel (deploy automático via GitHub) |
| Automação de keep-alive | Supabase Cron (`pg_cron`) |

### Estrutura de arquivos

```
ilha-capri/
├── api/
│   └── index.py        # Backend Flask (rotas + lógica)
├── templates/          # Templates HTML (Jinja2)
│   ├── _cartao_reserva.html # cartão de reserva (página inicial)
│   ├── _form_reserva.html  # formulário compartilhado (nova reserva / editar)
│   ├── resumo.html         # resumo do mês (admin)
│   ├── admin_edit_user.html
│   ├── base.html
│   ├── editar.html
│   ├── index.html
│   ├── login.html
│   ├── reservar.html
│   ├── signup.html
│   └── usuarios.html
├── tests/              # Testes automatizados (pytest, sem banco)
├── requirements.txt    # Dependências Python
├── requirements-dev.txt # pytest
├── vercel.json         # Configuração de deploy
├── .gitignore          # Arquivos ignorados (.env, venv/, *.bak)
├── README.md           # Visão geral do projeto
└── CONTEXTO.md         # Este arquivo
```

---

## 📏 Regras de negócio

### Reservas

- **Horário permitido**: 08:00 às 22:00 (no formulário, escolhido em lista de
  meia em meia hora; o servidor aceita qualquer horário válido, para não
  quebrar reservas antigas como 18:15)
- **Dias permitidos**: segunda a sábado (domingos bloqueados para limpeza)
- **Conflito de horário**: sistema impede duas reservas no mesmo intervalo
- **Regra dos 15 dias (sábados)**: cada unidade pode reservar apenas **um sábado** a cada 15 dias. Reservas em dias de semana não têm essa restrição. (A regra é por unidade, não por conta — evita burla com múltiplas contas.)
- **Cancelamento/edição**: morador pode editar/excluir suas próprias reservas
- **Reserva pelo admin**: só o admin escolhe a unidade da reserva (padrão: a dele).
  A reserva fica em nome do admin, com a unidade escolhida. O admin é isento da
  regra dos 15 dias, mas a reserva que ele faz **conta** para a unidade escolhida.
  Reserva excluída deixa de contar.
- **Fuso**: todo "hoje" usa `America/Sao_Paulo` (a Vercel roda em UTC)
- **Bloqueio**: moradores inadimplentes (marcados como `is_blocked`) não
  podem reservar nem editar reservas

### Cadastro

- **Uma conta por e-mail**
- **Múltiplas contas por unidade**: permitido atualmente (casais, família)
  - Futuro: avaliar bloqueio para 1 conta por unidade
- **Campos**: nome completo, e-mail, WhatsApp, unidade, senha
- **Unidade**: escolhida de uma lista fixa (101–108, 201–208, 301–308, 401–408).
  Cadastros antigos com valor fora da lista são preservados até o admin corrigir.

### Administrador

- **Síndico** tem acesso admin (`is_admin = true`)
- **Pode**: ver todos os moradores, editar dados, bloquear/desbloquear,
  criar/editar/excluir reservas de qualquer morador
- **Não pode**: remover seu próprio acesso de admin (proteção dupla:
  frontend + backend)

### Segurança

- Rotas de ação (delete, toggle_block) exigem **POST** (não GET)
- Sessão isolada por request (cliente Supabase recriado a cada chamada)
- Login renovado automaticamente com o `refresh_token`; se a renovação
  falhar, a sessão é limpa e o morador vê "Sua sessão expirou"
- RLS do Supabase ativo (Row Level Security)
- Chaves de API apenas em variáveis de ambiente (nunca no código)

---

## 🔑 Decisões de negócio tomadas

| Decisão | Status |
|---------|--------|
| Regra dos 15 dias **entre sábados** (por unidade) | ✅ Implementado |
| Bloquear vs deletar morador | ✅ **Só bloquear**. Deleção é feita direto no Supabase |
| Domingos bloqueados | ✅ Implementado |
| Horário 08h-22h | ✅ Implementado |
| Edição/deleção de reserva: apenas **dono** ou **admin** | ✅ Implementado |
| Múltiplas contas por unidade | ⚠️ Permitido por ora; futuro avaliar 1 conta por unidade |
| Admin reserva para qualquer unidade | ✅ Em nome do admin; conta na regra dos 15 dias da unidade |
| Unidade em lista fixa (32 unidades) | ✅ Implementado |
| "Minhas reservas" | ✅ Por unidade (inclui as feitas pelo síndico, sem botões para o morador) |
| Aviso no WhatsApp | ✅ Link `wa.me/?text=` sem número: a pessoa escolhe o contato; botão aparece uma vez após reservar |
| Resumo do mês | ✅ `/admin/resumo?mes=AAAA-MM` (só admin), sem exportação |
| Taxa/caução | ❌ Não há |
| Deletar morador | ✅ Manual (Auth + profiles). Rota do painel admin removida |
| Alterar e-mail do morador | ⚠️ Manual (direto no Auth). Sincronização automática será avaliada no futuro |

---

## 🗂️ Variáveis de ambiente necessárias

Configuradas no `.env` (local) e nas **Environment Variables** da Vercel
(produção). **Nunca commitar no Git.**

| Variável | Descrição |
|----------|-----------|
| `FLASK_SECRET_KEY` | Chave aleatória para sessões Flask (gerar com `secrets.token_hex(32)`) |
| `SUPABASE_URL` | URL do projeto Supabase |
| `SUPABASE_KEY` | Chave `anon public` do Supabase (respeita RLS) |

---

## 🤖 Automações

### Keep-alive do Supabase

O plano Free do Supabase pausa projetos após 7 dias sem atividade no banco.
Para evitar isso, há um **cron job** (`pg_cron`) que insere uma linha na
tabela `bd_ativo` a cada 3 dias:

```sql
SELECT cron.schedule(
  'projetoAtivo',
  '0 0 */3 * *',
  $$ INSERT INTO bd_ativo(num) VALUES(1); $$
);
```

Para verificar:
```sql
SELECT jobid, jobname, schedule, active FROM cron.job;
SELECT * FROM cron.job_run_details ORDER BY start_time DESC LIMIT 10;
```

---

## 🐛 Histórico de correções

### PRs mergeados

| PR | Descrição |
|----|-----------|
| #1 | Delete de reserva exigia apenas estar logado — corrigido para POST + validação de dono/admin |
| #2 | Validações no backend (senhas, datas, horários) + refactor do cliente Supabase (isolamento por request) |
| #3 | Regra dos 15 dias por unidade + rotas admin POST + proteção admin auto-rebaixar + WhatsApp vazio + logging |
| #4 | Regra dos 15 dias só entre sábados + edição/deleção apenas pelo dono/admin + robustez com IDs inválidos |
| #5 | Atualização do rodapé (footer) com contato de suporte para problemas de acesso e ajustes de legibilidade |
| (a definir) | "Minhas reservas" no topo, botão "Avisar no WhatsApp" após reservar e "Resumo do mês" para o admin |
| #8 | Interface mais legível (texto maior, botões com texto, horário por lista, datas com dia da semana, mensagens coloridas) + pendências pequenas |
| #7 | Fuso de Brasília, hora digitada, renovação de login, unidade por lista, admin reserva para qualquer unidade, testes automatizados |

### Bugs corrigidos (referência)

- `/delete/<id>` sem verificação de dono
- Bloqueado conseguia editar reservas
- Secret key com fallback inseguro
- Falta de validação `fim > inicio` (reservar e editar)
- Permitia reservas em datas passadas
- WhatsApp vazio gerava link quebrado
- `except:` nu escondia erros reais
- Ações destrutivas via GET (vulnerável a CSRF)
- `confirm_password` ignorado no signup
- Admin podia se rebaixar sem querer
- Regra dos 15 dias era por conta, não por unidade
- Servidor em UTC: das 21h à meia-noite as reservas do dia sumiam e reservar para hoje dava "data passada"
- Hora digitada como "18" ou "9" causava erro 500 (`formatTime`)
- Login caía após 1h e o botão "Sair" continuava aparecendo
- Unidade em texto livre permitia burlar a regra dos 15 dias ("101" ≠ "Apto 101")
- `toggle_block` e edição de morador quebravam com id inválido
- Erro de cadastro aparecia em inglês
- Calendário permitia datas passadas; domingo só era recusado depois de enviar
- Mensagens de sucesso e erro tinham a mesma cor
- Senhas diferentes no cadastro só eram detectadas no servidor, e o formulário se apagava em caso de erro
- "Total de usos" contava a reserva de hoje (e contava por conta, não por unidade)
- Cancelar reserva podia dar erro 500 se o banco falhasse
- Morador sem unidade recebia "Selecione uma unidade válida" sem ter o campo
- Erro ao reservar ou editar apagava o que a pessoa tinha escolhido
- iPhones antigos deixavam escolher data passada (agora o próprio formulário avisa)

---

## 📝 Bugs conhecidos / melhorias pendentes

### 🔴 Alta prioridade

- **Perfil duplicado em e-mail repetido**: se o Supabase Auth estiver sem
  "Confirm email", pode gerar `profiles` duplicados com mesmo e-mail
- **Alterar e-mail só no profile**: a função de admin altera o e-mail em
  `profiles`, mas não em `auth.users` — pode causar divergência. O morador
  continua logando com o e-mail **antigo** mesmo após a edição.
  - **Solução temporária**: alterar o e-mail **direto no Supabase Auth**
    (Authentication → Users → editar e-mail do usuário)
  - **Solução definitiva (a implementar)**: sincronizar com `service_role`
    ou remover o campo de e-mail da tela de edição

### 🟡 Média prioridade

- **Renovação de login perdida**: se a página fechar no meio de uma
  renovação de login, o próximo acesso pede login de novo (efeito do
  refresh token rotativo do Supabase; só incomoda, não expõe dados)

### 🟢 Baixa prioridade / arquitetura

- **CSRF**: formulários POST não têm token CSRF, mas o cookie de sessão é
  `SameSite=Lax` (não vai em POST vindo de outro site), o que cobre o
  ataque comum. Flask-WTF é opcional.
- **Testes automatizados**: cobrem regras puras e algumas rotas (sem banco); fluxos com Supabase ainda são testados manualmente
- **Sem error handler global** (`@app.errorhandler`)
- **Logging estruturado**: hoje usa `app.logger.error` simples
- **Chamadas extras ao Supabase**: cada página valida o login (1–2 chamadas);
  irrelevante na escala do condomínio

---

## 🚀 Processo de desenvolvimento

### Setup local

```bash
git clone https://github.com/JulioCesarV/ilha-capri.git
cd ilha-capri
py -m venv venv                    # Windows (ou python3 -m venv venv)
venv\Scripts\Activate.ps1          # Windows (ou source venv/bin/activate)
pip install -r requirements.txt
```

Criar `.env` na raiz com as 3 variáveis.

Rodar:
```bash
py api\index.py
```

Acessar: http://127.0.0.1:5000

### Fluxo de trabalho

1. Criar branch: `git checkout -b fix/nome-da-correcao`
2. Aplicar mudanças
3. Testar localmente
4. Commit: `git commit -m "fix: descrição"`
5. Push: `git push origin fix/nome-da-correcao`
6. Abrir PR no GitHub
7. Merge → Vercel deploya automaticamente
8. Testar em produção

### Rollback em produção

Se algo quebrar:

1. Vercel → **Deployments**
2. Encontrar o deploy anterior estável
3. Menu **"..."** → **Promote to Production**

Isso reverte instantaneamente.

---

## 🆘 Situações de emergência

### Banco fora do ar

1. Verificar status do Supabase: https://status.supabase.com/
2. Se o projeto estiver pausado (Free tier), restaurar no painel

### Site fora do ar

1. Vercel → **Deployments** → verificar logs do último deploy
2. Se o último estiver com erro, fazer rollback pro anterior

### Erro em produção que não aparece em local

1. Vercel → **Deployments** → último deploy → **Functions** → **Logs**
2. Como o código tem `app.logger.error`, os erros reais aparecem nos logs

### Deletar um morador definitivamente

Para remover um morador **completamente** do sistema (permitindo recadastro
com o mesmo e-mail), é preciso apagar em **dois lugares**:

1. **Supabase Auth**: Authentication → Users → buscar e-mail → "Delete user"
   - Isso libera o e-mail para recadastro
2. **Supabase Table Editor**: tabela `profiles` → apagar a linha
   - Isso remove os dados do condomínio (nome, unidade, etc.)

**Ordem recomendada**: Auth primeiro, depois profile.

### Usuário preso no sistema (órfão)

**Sintoma**: morador tenta se cadastrar e recebe erro "User already registered".

**Causa**: o profile foi apagado, mas o usuário em `auth.users` ainda existe.

**Solução**:
1. Supabase → Authentication → Users
2. Buscar pelo e-mail
3. "Delete user"
4. Morador pode se cadastrar novamente

### Reserva presa / conflito

- Supabase → Table Editor → `reservations` → apagar ou editar linha

---

## 🔐 Acessos e contas

**Este documento é público. Não inclui credenciais.**

Para informações de acesso (Supabase, Vercel, GitHub), consulte o
mantenedor do projeto: [@JulioCesarV](https://github.com/JulioCesarV).

---

## 🎯 Recomendações para o futuro

### Curto prazo (quando houver tempo)

1. **Impedir contas duplicadas por unidade** — decidir com o síndico se
   passa a ser 1 conta por unidade (bloqueio no signup + aviso aos moradores)
2. **Unificar e-mail entre `profiles` e `auth.users`** — decidir se o
   e-mail é editável pelo admin e sincronizar os dois lados
3. **Observar moradores idosos usando o sistema** — 10 minutos vendo onde
   hesitam valem mais que palpites para a próxima rodada de interface

### Médio prazo

4. **Notificações por e-mail** — avisar moradores sobre confirmação,
   cancelamento e lembretes de reserva
5. **Ampliar testes automatizados** — fluxos com banco (login, reserva, delete)
6. **Ampliar o resumo do mês** — exportar planilha, incluir inadimplentes
7. **Token CSRF (Flask-WTF)** — reforço opcional; `SameSite=Lax` já cobre o caso comum

### Longo prazo

8. **PWA (Progressive Web App)** — permitir instalação no celular
9. **Notificações push** — lembretes automáticos
10. **Histórico de auditoria** — registrar quem alterou o quê
11. **Logs estruturados** — enviar para serviço externo (Sentry, etc)
12. **Multi-área** — suportar outras áreas (salão de festas, churrasqueira)

---

## 📄 Licença

Projeto desenvolvido para fins **não lucrativos** e de uso **exclusivo**
do Residencial Ilha de Capri.

---

**Última atualização**: 04/12/2026
**Mantenedor**: [@JulioCesarV](https://github.com/JulioCesarV)
