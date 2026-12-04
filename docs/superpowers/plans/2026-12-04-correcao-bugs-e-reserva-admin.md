# Correção de bugs + reserva do admin para qualquer unidade — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Corrigir fuso horário, hora digitada, sessão que expira, unidade em texto livre e erros menores, e permitir que só o admin reserve para qualquer unidade.

**Architecture:** Tudo continua em `api/index.py` (padrão do projeto; evita risco de import entre módulos no runtime Python da Vercel). A lógica nova vira **funções puras** no topo do arquivo, testáveis com pytest sem banco; as rotas só buscam dados no Supabase e chamam essas funções. O usuário logado é resolvido uma vez por request em `before_request` (`g.user`).

**Tech Stack:** Python 3.12, Flask 3.1, supabase-py 2.33 (`auth.get_user(jwt)`, `auth.refresh_session(refresh_token) -> AuthResponse`), Jinja2, Tailwind via CDN, pytest.

**Spec:** `docs/superpowers/specs/2026-12-04-correcao-bugs-e-reserva-admin-design.md`

## Global Constraints

- **Nenhuma alteração no banco** (schema, RLS, dados). Só código.
- **Nunca** `git push` nem merge sem autorização explícita do Julio. Commits só na branch `fix/bugs-e-reserva-admin`.
- Testes **nunca** acessam o Supabase real: `tests/conftest.py` define `FLASK_SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_KEY` falsos antes de importar o app (`load_dotenv` não sobrescreve variáveis já definidas).
- Fuso: `ZoneInfo("America/Sao_Paulo")`; `tzdata` em `requirements.txt`.
- Unidades válidas (exatamente 32): 101–108, 201–208, 301–308, 401–408, como strings.
- Horário permitido 08:00–22:00; domingo proibido; fim > início; data não pode ser passada — textos das mensagens existentes mantidos.
- Admin isento da regra dos 15 dias; reserva do admin conta para a unidade escolhida; reserva excluída não conta.
- Mensagens ao usuário em português, com o mesmo estilo de emoji das existentes (`⚠️`, `✅`).
- Rodar testes: `venv/bin/python -m pytest -q`.

## Review Focus

1. **Morador já logado antes do deploy** (sessão sem `refresh_token`): ao expirar, deve ver "Sua sessão expirou" e não um erro — teste em Task 5.
2. **Unidade legada fora da lista** (ex.: perfil do admin "Apto 407", reserva antiga "101A"): a lista de escolha não pode trocar o valor silenciosamente para "101"; deve mostrar o valor atual selecionado e o servidor deve aceitá-lo — testes em Task 3 e Task 4.
3. **Morador comum enviando `unidade` no formulário** (manipulado): servidor ignora e usa a unidade do perfil — teste em Task 4.
4. **Limites de horário**: "08:00"–"22:00" aceito; "21:30"–"22:30" e "07:59" recusados; fim igual ao início recusado — testes em Task 2.
5. **Reserva para hoje entre 21h e 23h59 de Brasília** (servidor em UTC já virou o dia) deve ser aceita — testes em Task 1 e Task 2.

---

### Task 1: Base de testes + fuso horário de Brasília

**Files:**
- Create: `requirements-dev.txt` (`-r requirements.txt` + `pytest`)
- Create: `tests/conftest.py`, `tests/test_regras.py`
- Modify: `requirements.txt` (adicionar `tzdata`)
- Modify: `api/index.py` (linhas 90, 193, 265, 318 — todo `datetime.now()`)

**Interfaces:**
- Produces: `FUSO: ZoneInfo`; `hoje(agora_utc: datetime | None = None) -> date` (data atual em Brasília; `agora_utc` só para testes, deve ser *aware*).
- Produces (conftest): fixture-free import — `sys.path` inclui `api/`, então os testes fazem `import index`.

- [ ] **Step 1:** Criar `requirements-dev.txt`, adicionar `tzdata` ao `requirements.txt`, instalar: `venv/bin/pip install -r requirements-dev.txt`.
- [ ] **Step 2:** `tests/conftest.py`: `os.environ.setdefault(...)` para as três variáveis com valores falsos (`SUPABASE_URL="http://localhost.invalid"`) e `sys.path.insert(0, <raiz>/api)`.
- [ ] **Step 3: Testes que falham**

```python
from datetime import datetime, timezone, date
import index

def test_hoje_apos_21h_brasilia_ainda_e_o_mesmo_dia():
    # 05/12 01:30 UTC == 04/12 22:30 em Brasília
    assert index.hoje(datetime(2026, 12, 5, 1, 30, tzinfo=timezone.utc)) == date(2026, 12, 4)

def test_hoje_de_manha():
    assert index.hoje(datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)) == date(2026, 12, 4)
```

- [ ] **Step 4:** `venv/bin/python -m pytest -q` → FAIL (`hoje` não existe).
- [ ] **Step 5:** Implementar `FUSO` e `hoje()` em `api/index.py`; trocar os 4 usos de `datetime.now()` por `hoje()` (em `index()` usar `hoje().isoformat()`).
- [ ] **Step 6:** `venv/bin/python -m pytest -q` → PASS; `grep -n "datetime.now" api/index.py` → nenhuma linha.
- [ ] **Step 7:** Commit `fix: usa horário de Brasília em vez de UTC`.

---

### Task 2: Hora digitada e validação única de reserva

**Files:**
- Modify: `api/index.py` (rotas `reservar` e `editar`: substituir os blocos de validação duplicados, linhas ~162–199 e ~234–271)
- Modify: `templates/base.html` (funções JS `formatTime`/`validateTime`)
- Test: `tests/test_regras.py`

**Interfaces:**
- Consumes: `hoje()` (Task 1).
- Produces: `normalizar_hora(texto: str | None) -> str | None` → `"HH:MM"` ou `None`.
- Produces: `validar_reserva(data_str, inicio_str, fim_str, hoje_ref: date) -> tuple[dict | None, str | None]` → `({"data": "YYYY-MM-DD", "data_obj": date, "inicio": "HH:MM", "fim": "HH:MM"}, None)` ou `(None, "<mensagem>")`.

Regras de `normalizar_hora` (aplicar após `strip()`):
- com `:` → `H:MM` ou `HH:MM` (minutos com exatamente 2 dígitos) ou `HH:` / `H:` (= `:00`);
- só dígitos → 1–2 dígitos = hora; 3 dígitos = `H` + `MM`; 4 dígitos = `HH` + `MM`;
- hora 0–23, minuto 0–59; qualquer outra coisa → `None`.

Ordem e mensagens de `validar_reserva` (primeira que falhar vence):
1. data inválida → `"⚠️ Erro: Data inválida."`
2. hora inválida → `"⚠️ Erro: Horário inválido. Use o formato HH:MM (ex: 18:00)."`
3. fora de 08:00–22:00 → `"⚠️ Erro: Horário permitido apenas das 08:00 às 22:00."`
4. domingo → `"⚠️ Erro: Não são permitidas reservas aos domingos."`
5. fim ≤ início → `"⚠️ Erro: O horário final deve ser depois do horário inicial."`
6. data < `hoje_ref` → `"⚠️ Erro: Não é possível reservar para datas passadas."`

- [ ] **Step 1: Testes que falham**

```python
import pytest
from datetime import date
import index

@pytest.mark.parametrize("entrada,esperado", [
    ("18", "18:00"), ("9", "09:00"), ("930", "09:30"), ("0930", "09:30"),
    ("9:30", "09:30"), ("09:30", "09:30"), (" 18:00 ", "18:00"), ("18:", "18:00"),
    ("24", None), ("9:75", None), ("18:5", None), ("12345", None), ("", None),
    (None, None), ("abc", None),
])
def test_normalizar_hora(entrada, esperado):
    assert index.normalizar_hora(entrada) == esperado

HOJE = date(2026, 12, 4)  # sexta

def test_valida_e_normaliza():
    ok, erro = index.validar_reserva("2026-12-05", "18", "2130", HOJE)
    assert erro is None and ok["inicio"] == "18:00" and ok["fim"] == "21:30"

def test_reserva_para_hoje_e_aceita():
    assert index.validar_reserva("2026-12-04", "19:00", "22:00", HOJE)[1] is None

@pytest.mark.parametrize("data,ini,fim,trecho", [
    ("lixo", "10:00", "12:00", "Data inválida"),
    ("2026-12-05", "9:75", "12:00", "Horário inválido"),
    ("2026-12-05", "07:59", "12:00", "08:00 às 22:00"),
    ("2026-12-05", "21:30", "22:30", "08:00 às 22:00"),
    ("2026-12-06", "10:00", "12:00", "domingos"),
    ("2026-12-05", "12:00", "12:00", "horário final"),
    ("2026-12-03", "10:00", "12:00", "datas passadas"),
])
def test_recusas(data, ini, fim, trecho):
    ok, erro = index.validar_reserva(data, ini, fim, HOJE)
    assert ok is None and trecho in erro

def test_limites_exatos_aceitos():
    assert index.validar_reserva("2026-12-05", "08:00", "22:00", HOJE)[1] is None
```

- [ ] **Step 2:** `venv/bin/python -m pytest -q` → FAIL.
- [ ] **Step 3:** Implementar as duas funções. Nas rotas `reservar` e `editar`: chamar `validar_reserva(..., hoje())` **antes** da regra dos 15 dias; em erro, `flash` + redirect (como hoje); usar os valores normalizados em `verificar_conflito`, na regra dos 15 dias e no insert/update.
- [ ] **Step 4:** JS em `base.html`: `formatTime` passa a só filtrar (manter dígitos e `:`, máx. 5 chars); `validateTime` aplica as mesmas regras de `normalizar_hora` ao sair do campo — válido → reescreve como `HH:MM`; inválido e não vazio → limpa e `alert('Horário inválido. Digite, por exemplo, 18:00')`.
- [ ] **Step 5:** `venv/bin/python -m pytest -q` → PASS.
- [ ] **Step 6:** Verificação do JS **sem** rodar o app (o `.env` local aponta para o banco de produção): copiar o `<script>` para um HTML de rascunho no scratchpad com um `<input oninput="formatTime(this)" onblur="validateTime(this)">` e testar "18", "9", "930", "9:30", "25" → `18:00`, `09:00`, `09:30`, `09:30`, alerta (pode ser via `node` chamando a mesma lógica de normalização).
- [ ] **Step 7:** Commit `fix: aceita hora digitada como 18, 930 ou 9:30 e evita erro 500`.

---

### Task 3: Unidade por lista (cadastro e edição de morador)

**Files:**
- Modify: `api/index.py` (`signup`, `admin_editar_usuario`)
- Modify: `templates/signup.html`, `templates/admin_edit_user.html`
- Test: `tests/test_regras.py`

**Interfaces:**
- Produces: `UNIDADES: list[str]` (32 itens, ordem 101…108, 201…, 401…408).
- Produces: `unidade_permitida(valor: str | None, extras: tuple[str, ...] = ()) -> bool` → `True` se `valor` está em `UNIDADES` ou em `extras` (valores legados aceitos, ex.: unidade atual do perfil). `None`/vazio → `False`.
- Produces: `mensagem_erro_cadastro(erro: Exception) -> str`.
- Templates recebem `unidades=UNIDADES`.

Mapa de `mensagem_erro_cadastro` (por trecho do texto do erro, sem diferenciar maiúsculas):
- `"already registered"` → `"⚠️ Este e-mail já está cadastrado. Tente entrar ou fale com o suporte."`
- `"password"` → `"⚠️ A senha deve ter pelo menos 6 caracteres."`
- outro → `"⚠️ Não foi possível criar a conta. Verifique os dados e tente novamente."`

- [ ] **Step 1: Testes que falham**

```python
def test_unidades():
    assert len(index.UNIDADES) == 32
    assert index.UNIDADES[0] == "101" and index.UNIDADES[-1] == "408"
    assert "109" not in index.UNIDADES and "500" not in index.UNIDADES

def test_unidade_permitida():
    assert index.unidade_permitida("305")
    assert not index.unidade_permitida("Apto 101")
    assert not index.unidade_permitida("")
    assert index.unidade_permitida("Apto 101", extras=("Apto 101",))

def test_mensagens_de_cadastro():
    assert "já está cadastrado" in index.mensagem_erro_cadastro(Exception("User already registered"))
    assert "6 caracteres" in index.mensagem_erro_cadastro(Exception("Password should be at least 6 characters"))
    assert "Não foi possível" in index.mensagem_erro_cadastro(Exception("boom"))
```

- [ ] **Step 2:** pytest → FAIL.
- [ ] **Step 3:** Implementar. `signup`: validar `unidade_permitida(unidade)` antes do `sign_up` (erro: `"⚠️ Selecione uma unidade válida."`); no `except`, `app.logger.error` + `flash(mensagem_erro_cadastro(e))`. `admin_editar_usuario` POST: buscar a unidade atual do alvo e aceitar `unidade_permitida(valor, extras=(atual,))`; senão `flash("⚠️ Selecione uma unidade válida.")` e redirect para a própria edição.
- [ ] **Step 4:** Templates: `<select name="unidade" required>` com primeira opção vazia `"Selecione sua unidade"` (signup) e uma `<option>` por unidade. Em `admin_edit_user.html`, se `u.unit_number` não estiver em `unidades`, incluir `<option value="{{u.unit_number}}" selected>{{u.unit_number}} (fora da lista)</option>`; caso contrário, selecionar a atual.
- [ ] **Step 5:** pytest → PASS.
- [ ] **Step 6:** Commit `fix: unidade escolhida de uma lista com as 32 unidades`.

---

### Task 4: Admin reserva para qualquer unidade + regra dos 15 dias pura

**Files:**
- Modify: `api/index.py` (`validar_sabado_15_dias`, `reservar`, `editar`)
- Modify: `templates/reservar.html`, `templates/editar.html`
- Test: `tests/test_regras.py`

**Interfaces:**
- Consumes: `UNIDADES`, `unidade_permitida` (Task 3); `validar_reserva` (Task 2).
- Produces: `unidade_da_reserva(user: dict, unidade_form: str | None, unidade_atual: str | None = None) -> str | None` → morador comum: sempre `user["unit_number"]` (ignora o form); admin: `unidade_form` se `unidade_permitida(unidade_form, extras=(user["unit_number"], unidade_atual))`, senão `None`.
- Produces: `sabado_em_conflito(data_nova: date, reservas: list[dict], reserva_id_atual=None) -> str | None` → data `dd/mm/YYYY` do sábado em conflito (diferença < 15 dias) ou `None`. `reservas` = linhas `{id, reservation_date}` da unidade; ignora não-sábados e o `reserva_id_atual`. Não olha `user_id`.
- `validar_sabado_15_dias(unit_number, data_str, reserva_id_atual=None)` mantém a assinatura e vira: busca no banco + `sabado_em_conflito`.

- [ ] **Step 1: Testes que falham**

```python
from datetime import date
MORADOR = {"id": "m1", "unit_number": "101", "is_admin": False}
ADMIN = {"id": "a1", "unit_number": "407", "is_admin": True}

def test_morador_nao_escolhe_unidade():
    assert index.unidade_da_reserva(MORADOR, "305") == "101"

def test_admin_escolhe_unidade():
    assert index.unidade_da_reserva(ADMIN, "101") == "101"
    assert index.unidade_da_reserva(ADMIN, "999") is None

def test_admin_com_unidade_legada():
    admin = {**ADMIN, "unit_number": "Apto 407"}
    assert index.unidade_da_reserva(admin, "Apto 407") == "Apto 407"
    assert index.unidade_da_reserva(ADMIN, "101A", unidade_atual="101A") == "101A"

SAB = date(2026, 12, 12)
def r(id_, iso): return {"id": id_, "reservation_date": iso}

def test_reserva_feita_pelo_admin_conta_para_a_unidade():
    # a linha veio da busca por unit_number; quem criou não importa
    assert index.sabado_em_conflito(SAB, [r(1, "2026-12-05")]) == "05/12/2026"

def test_intervalos():
    assert index.sabado_em_conflito(SAB, [r(1, "2026-11-28")]) == "28/11/2026"  # 14 dias
    assert index.sabado_em_conflito(SAB, [r(1, "2026-11-21")]) is None          # 21 dias
    assert index.sabado_em_conflito(SAB, [r(1, "2026-12-26")]) == "26/12/2026"  # futuro

def test_ignora_dias_de_semana_e_a_propria_reserva():
    assert index.sabado_em_conflito(SAB, [r(1, "2026-12-10")]) is None
    assert index.sabado_em_conflito(SAB, [r(7, "2026-12-05")], reserva_id_atual="7") is None

def test_reserva_excluida_nao_conta():
    assert index.sabado_em_conflito(SAB, []) is None
```

- [ ] **Step 2:** pytest → FAIL.
- [ ] **Step 3:** Implementar as funções. `reservar` POST: `unidade = unidade_da_reserva(g.user, request.form.get("unidade"))`; `None` → `flash("⚠️ Selecione uma unidade válida.")`. Regra dos 15 dias só para não-admin (inalterado), usando a unidade do perfil. Insert com `unit_number=unidade`, `user_id` do admin; envolver em `try/except` → log + `flash("⚠️ Não foi possível salvar a reserva. Tente novamente ou fale com o síndico.")`. `editar` POST: idem com `unidade_atual=res_data["unit_number"]`; incluir `unit_number` no update **só se admin**; mesmo `try/except` no update.
- [ ] **Step 4:** Templates: passar `user` e `unidades` para `reservar.html` e `editar.html`. Só `{% if user.is_admin %}`: `<select name="unidade">` com rótulo "Unidade", padrão = unidade do admin (reservar) / unidade da reserva (editar); se o padrão não estiver em `unidades`, incluí-lo como opção extra selecionada.
- [ ] **Step 5:** pytest → PASS.
- [ ] **Step 6:** Commit `feat: admin pode reservar para qualquer unidade`.

---

### Task 5: Sessão que se renova + aviso quando expira

**Files:**
- Modify: `api/index.py` (`get_logged_user` → `before_request`; `login`; todas as rotas que chamam `get_logged_user()` passam a usar `g.user`; context processor)
- Modify: `templates/base.html` (condição do "Sair")
- Test: `tests/test_sessao.py`

**Interfaces:**
- Produces: `resolver_usuario_auth(auth, sessao: dict) -> tuple[str | None, bool]` → `(user_id, expirou)`. `auth` é o `db.auth` (tem `get_user(jwt)` e `refresh_session(refresh_token)`); `sessao` é a `session` do Flask (ou dict nos testes). Comportamento:
  - sem `supabase_token` → `(None, False)`;
  - `get_user` retorna usuário → `(id, False)`;
  - `get_user` falha/sem usuário e há `refresh_token` → `refresh_session`; sucesso grava **os dois** novos tokens em `sessao` (o refresh token do Supabase é rotativo) → `(id, False)`;
  - qualquer outro caso → `(None, True)`.
- Produces: `g.user: dict | None` (perfil) em todo request; template recebe `usuario_logado` via `@app.context_processor`.
- `login` grava `session["supabase_token"]` e `session["refresh_token"]`.

- [ ] **Step 1: Testes que falham** (`tests/test_sessao.py`, com dublê simples)

```python
import index

class U:  # imita a resposta do supabase
    def __init__(self, **kw): self.__dict__.update(kw)

class AuthFalso:
    def __init__(self, validos=(), refresh_ok=None):
        self.validos, self.refresh_ok = set(validos), refresh_ok
    def get_user(self, jwt):
        if jwt in self.validos: return U(user=U(id="u1"))
        raise Exception("JWT expired")
    def refresh_session(self, rt):
        if rt == self.refresh_ok:
            return U(session=U(access_token="novo", refresh_token="rt2"), user=U(id="u1"))
        raise Exception("Invalid Refresh Token")

def test_sem_token():
    assert index.resolver_usuario_auth(AuthFalso(), {}) == (None, False)

def test_token_valido():
    assert index.resolver_usuario_auth(AuthFalso(validos={"t"}), {"supabase_token": "t"}) == ("u1", False)

def test_renova_e_grava_os_dois_tokens():
    s = {"supabase_token": "velho", "refresh_token": "rt1"}
    assert index.resolver_usuario_auth(AuthFalso(refresh_ok="rt1"), s) == ("u1", False)
    assert s == {"supabase_token": "novo", "refresh_token": "rt2"}

def test_refresh_invalido_expira():
    s = {"supabase_token": "velho", "refresh_token": "rtX"}
    assert index.resolver_usuario_auth(AuthFalso(refresh_ok="rt1"), s) == (None, True)

def test_sessao_antiga_sem_refresh_expira():
    assert index.resolver_usuario_auth(AuthFalso(), {"supabase_token": "velho"}) == (None, True)
```

- [ ] **Step 2:** pytest → FAIL.
- [ ] **Step 3:** Implementar `resolver_usuario_auth`. `@app.before_request carregar_usuario()`: chama-o com `get_supabase().auth` e `session`; se `expirou` → `session.clear()` + `flash("⚠️ Sua sessão expirou. Entre novamente.")`; se há `user_id` → busca o perfil com `get_supabase()` (criado **depois** da renovação, para usar o token novo) e põe em `g.user`; erros de banco → log e `g.user = None` (sem limpar a sessão). Remover `get_logged_user` e trocar todos os usos por `g.user`.
- [ ] **Step 4:** `base.html`: `{% if usuario_logado %}` no lugar de `{% if session.get('supabase_token') %}`.
- [ ] **Step 5:** pytest → PASS; `grep -n "get_logged_user" api/index.py` → nada.
- [ ] **Step 6:** Commit `fix: renova login automaticamente e avisa quando a sessão expira`.

---

### Task 6: Erros menores do admin

**Files:**
- Modify: `api/index.py` (`toggle_block`, `admin_editar_usuario` GET, remover `admin_delete_usuario`)
- Test: `tests/test_rotas.py`

**Interfaces:** nenhuma nova.

- [ ] **Step 1: Teste que falha**

```python
import index

def test_rota_de_excluir_morador_removida():
    regras = {r.rule for r in index.app.url_map.iter_rules()}
    assert "/admin/usuario/delete/<id>" not in regras
```

- [ ] **Step 2:** pytest → FAIL.
- [ ] **Step 3:** Remover `admin_delete_usuario`. `toggle_block`: `.maybe_single()` em `try/except`; alvo inexistente → `flash("⚠️ Morador não encontrado.")` + redirect para `admin_usuarios`. `admin_editar_usuario` GET com alvo inexistente → mesmo tratamento.
- [ ] **Step 4:** pytest → PASS; `grep -rn "usuario/delete" templates api` → nada.
- [ ] **Step 5:** Commit `fix: rotas do admin não quebram com id inválido; remove exclusão de morador`.

---

### Task 7: Documentação + revisão final (sem push)

**Files:**
- Modify: `README.md`, `CONTEXTO.md`

- [ ] **Step 1:** README: unidade por lista; admin reserva para qualquer unidade (padrão = a dele); seção "Testes" com `pip install -r requirements-dev.txt` e `python -m pytest -q`.
- [ ] **Step 2:** CONTEXTO.md: mover para "Bugs corrigidos" fuso horário, hora digitada (`formatTime`), sessão de 1h, unidade em texto livre, `toggle_block`; remover do "Decisões" a rota de deleção pendente; registrar que a reserva do admin conta para a regra dos 15 dias da unidade escolhida; adicionar linha do PR na tabela (número a preencher quando o PR existir); atualizar "Última atualização".
- [ ] **Step 3:** `venv/bin/python -m pytest -q` → tudo PASS; `venv/bin/python -c "import sys; sys.path.insert(0,'api'); import index"` com env falsas → importa sem erro.
- [ ] **Step 4:** Commit `docs: atualiza README e CONTEXTO com as correções`.
- [ ] **Step 5: PARAR.** Pedir ao Julio autorização para `git push -u origin fix/bugs-e-reserva-admin`. Depois do push, entregar o roteiro de teste no preview da Vercel (abaixo) e só abrir o PR com o OK dele. **Não fazer merge.**

**Roteiro de teste no preview** (preview provavelmente usa o banco de produção — criar e apagar o que for de teste):
1. Login → navegar → "Sair" aparece; recarregar após >1h (ou no dia seguinte) continua logado.
2. Nova reserva em dia útil futuro digitando "18" e "2130" → salva 18:00–21:30. Excluir.
3. Admin: nova reserva escolhendo outra unidade (ex.: 101) → aparece "Unidade 101" na lista. (Se der "Não foi possível salvar", é RLS — avisar.) Excluir.
4. Admin: reservar um sábado para uma unidade de teste; com uma conta de morador dessa unidade, tentar o sábado seguinte → aviso do regimento. Excluir a reserva do admin → morador consegue. Excluir.
5. Cadastro: lista de unidades aparece; e-mail já usado → mensagem em português.
6. Painel admin: editar morador com unidade antiga fora da lista → aparece "(fora da lista)" e salvar não a altera.
