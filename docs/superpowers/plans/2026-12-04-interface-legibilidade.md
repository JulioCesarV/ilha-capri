# Interface mais legível + pendências pequenas — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deixar as telas legíveis e fáceis no celular (texto maior, botões com texto, horário por lista, datas com dia da semana, mensagens coloridas) e fechar as pendências pequenas.

**Architecture:** Mesmo padrão da rodada anterior: lógica nova em funções puras no topo de `api/index.py`, testadas com pytest sem banco; templates Jinja testados por renderização (`tests/test_templates.py`, helper `renderizar`). Layout conferido por capturas do Firefox headless em larguras de celular.

**Tech Stack:** Flask 3.1, Jinja2, Tailwind via CDN, pytest, Firefox headless (`firefox --headless --screenshot`).

**Spec:** `docs/superpowers/specs/2026-12-04-interface-legibilidade-design.md`

## Global Constraints

- Nenhuma alteração no banco. Nunca `git push`/merge sem autorização do Julio. Branch `feat/interface-legibilidade`.
- Nunca rodar o app com o `.env` (aponta para produção). Testes: `venv/bin/python -m pytest -q`.
- Todo `<input>` e `<select>`: fonte ≥ 16px (`text-base` ou maior) e altura ≥ 48px (`h-12`+ / `py-3`+ com `text-base`).
- Nenhuma classe `text-[9px]`, `text-[10px]`, `text-[11px]` nos templates; rótulos de campo `text-base`, cor `slate-600` ou mais escura.
- Visual continua azul/branco; nada de `type="time"`.
- Servidor continua aceitando qualquer horário válido (grade de 30 min é só do formulário).
- Textos fixos: botões "Editar" / "Cancelar"; confirmação `Cancelar a reserva de {{ data por extenso }}?`; primeira opção dos horários "Escolha"; aviso de domingo "Domingo não pode: a área fica fechada para limpeza. Escolha outro dia."; senhas diferentes "As senhas não são iguais."; sem unidade "⚠️ Seu cadastro está sem unidade. Fale com o síndico."

## Review Focus

1. **Reserva antiga com horário fora da grade** (ex.: 18:15–21:45) aberta na edição: os selects mostram esses horários selecionados e salvar sem mexer mantém o horário — teste em Task 3.
2. **Celular estreito (320px)**: os dois selects lado a lado não vazam da tela — captura em Task 5 inclui 320px.
3. **Zoom do iPhone**: nenhum campo com fonte < 16px — teste por regex nos templates renderizados em Task 4.
4. **Cadastro com erro**: volta preenchido, mas **sem** as senhas — teste em Task 4.
5. **Calendário entre 21h e 23h59**: `min` da data é o dia de Brasília (`hoje()`), não UTC — teste em Task 3.

---

### Task 1: Funções de apoio + pendências do servidor

**Files:** Modify `api/index.py` (`index`, `delete`, `admin_usuarios`, `reservar`, `editar`); Test `tests/test_regras.py`, `tests/test_rotas.py`

**Interfaces — Produces:**
- `DIAS_SEMANA = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]`
- `data_por_extenso(d: date) -> str` → `"Sábado, 13/12"`
- `HORARIOS_INICIO: list[str]` (08:00…21:30, passo 30 min, 28 itens); `HORARIOS_FIM: list[str]` (08:30…22:00, 28 itens)
- `usos_anteriores(reservas: list[dict], hoje_ref: date) -> tuple[int, date | None]` → conta só `reservation_date < hoje_ref`; devolve (total, data mais recente)
- `mensagem_unidade_invalida(user: dict) -> str` → morador sem `unit_number`: texto "sem unidade" das Global Constraints; caso contrário `"⚠️ Selecione uma unidade válida."`

- [ ] **Step 1: Testes que falham**

```python
def test_data_por_extenso():
    assert index.data_por_extenso(date(2026, 12, 12)) == "Sábado, 12/12"
    assert index.data_por_extenso(date(2026, 12, 7)) == "Segunda, 07/12"

def test_grade_de_horarios():
    assert index.HORARIOS_INICIO[0] == "08:00" and index.HORARIOS_INICIO[-1] == "21:30"
    assert index.HORARIOS_FIM[0] == "08:30" and index.HORARIOS_FIM[-1] == "22:00"
    assert len(index.HORARIOS_INICIO) == len(index.HORARIOS_FIM) == 28

def test_usos_nao_contam_hoje_nem_futuro():
    rs = [{"reservation_date": d} for d in ("2026-11-28", "2026-12-01", "2026-12-04", "2026-12-20")]
    assert index.usos_anteriores(rs, date(2026, 12, 4)) == (2, date(2026, 12, 1))
    assert index.usos_anteriores([], date(2026, 12, 4)) == (0, None)

def test_mensagem_sem_unidade():
    assert "sem unidade" in index.mensagem_unidade_invalida({"is_admin": False, "unit_number": None})
    assert "Selecione" in index.mensagem_unidade_invalida({"is_admin": True, "unit_number": "407"})
```

E em `tests/test_rotas.py`: `test_excluir_reserva_com_banco_falhando_nao_quebra` — `before_request` com morador dono, `get_supabase` retornando db cujo `.delete()` lança `RuntimeError`; `POST /delete/1` → 302 e flash contendo `"Não foi possível cancelar"`.

- [ ] **Step 2:** pytest → FAIL.
- [ ] **Step 3:** Implementar. `index`: `r['display_date'] = data_por_extenso(...)`. `admin_usuarios`: usar `usos_anteriores`; `last_use = data_por_extenso(d)` ou `"Nenhuma"`. `reservar`/`editar`: trocar o flash de unidade inválida por `mensagem_unidade_invalida(user)`. `delete`: `try/except` no delete → log + `flash("⚠️ Não foi possível cancelar a reserva. Tente novamente.")`; sucesso vira `"✅ Reserva cancelada."`.
- [ ] **Step 4:** pytest → PASS. **Step 5:** Commit `fix: datas por extenso, contagem de usos e exclusão sem erro 500`.

---

### Task 2: Base — mensagens coloridas, texto maior, JS

**Files:** Modify `templates/base.html`; Test `tests/test_templates.py`

**Interfaces — Produces (JS global em base.html):** `avisarDomingo(input)` — se a data escolhida for domingo, limpa o campo e mostra o aviso (texto das Global Constraints) no elemento `#aviso-data`; senão esconde o aviso. Calcular o dia com `new Date(valor + "T12:00:00").getDay() === 0` (meio-dia evita erro de fuso).

- [ ] **Step 1: Testes que falham** — renderizar `login.html` dentro de `test_request_context()` após `flash("✅ Reserva realizada!")` e `flash("⚠️ Erro: x")`: o primeiro dentro de um elemento com `bg-green-`, o segundo com `bg-red-`; e `"formatTime" not in html`, `"avisarDomingo" in html`.
- [ ] **Step 2:** FAIL. **Step 3:** `base.html`: mensagens `✅` → verde (`bg-green-100 border-green-600 text-green-900`), demais → vermelho (`bg-red-100 border-red-600 text-red-900`), `text-base`; remover `formatTime`/`validateTime`/`normalizarHora`; adicionar `avisarDomingo`; rodapé `text-sm text-slate-600`; nav: "Sair" `text-base`.
- [ ] **Step 4:** PASS. **Step 5:** Commit `style: mensagens coloridas e texto maior na base`.

---

### Task 3: Nova reserva e edição — horários por lista, calendário

**Files:** Modify `templates/reservar.html`, `templates/editar.html`, `api/index.py` (contexto dos dois `render_template`); Test `tests/test_templates.py`

**Interfaces — Consumes:** `HORARIOS_INICIO`, `HORARIOS_FIM`, `hoje()`. **Produces:** os dois templates recebem `horarios_inicio`, `horarios_fim`, `hoje_iso` (= `hoje().isoformat()`).

Estrutura de cada select de horário (o que evita o layout quebrado):
`<div class="relative min-w-0">` + `<select class="appearance-none w-full min-w-0 h-14 pl-4 pr-10 bg-slate-50 border-2 border-slate-200 rounded-2xl text-lg font-bold text-slate-900">` + seta SVG `absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none`. Grade `grid grid-cols-2 gap-3`. Mesma estrutura no select de unidade do admin.

- [ ] **Step 1: Testes que falham**

```python
CTX = dict(unidades=index.UNIDADES, horarios_inicio=index.HORARIOS_INICIO,
           horarios_fim=index.HORARIOS_FIM, hoje_iso="2026-12-04")

def test_nova_reserva_tem_horarios_por_lista():
    html = renderizar("reservar.html", user={"is_admin": False, "unit_number": "101"}, **CTX)
    assert '<select name="inicio"' in html and '<select name="fim"' in html
    assert '<option value="21:30">' in html and '<option value="22:00">' in html
    assert 'type="text"' not in html and 'min="2026-12-04"' in html
    assert 'onchange="avisarDomingo(this)"' in html

def test_edicao_preserva_horario_fora_da_grade():
    r = {"reservation_date": "2026-12-12", "start_time": "18:15:00", "end_time": "21:45:00", "unit_number": "101"}
    html = renderizar("editar.html", r=r, user={"is_admin": False, "unit_number": "101"}, **CTX)
    assert '<option value="18:15" selected>' in html and '<option value="21:45" selected>' in html

def test_edicao_seleciona_horario_da_grade():
    r = {"reservation_date": "2026-12-12", "start_time": "18:00:00", "end_time": "22:00:00", "unit_number": "101"}
    html = renderizar("editar.html", r=r, user={"is_admin": False, "unit_number": "101"}, **CTX)
    assert '<option value="18:00" selected>' in html and html.count("selected>") == 2

def test_admin_sem_unidade_ve_escolha():
    html = renderizar("reservar.html", user={"is_admin": True, "unit_number": None}, **CTX)
    assert '<option value="" disabled selected>Escolha a unidade</option>' in html
```

(Atualizar os testes existentes de `reservar.html`/`editar.html` para passar `**CTX`.) Teste de rota: `test_reservar_usa_hoje_de_brasilia` — monkeypatch `index.hoje` → `date(2026,12,4)`, `before_request` com morador, `GET /reservar` contém `min="2026-12-04"`.

- [ ] **Step 2:** FAIL. **Step 3:** Implementar templates (rótulos `text-base font-semibold text-slate-700`, sem caixa alta; botão principal `text-lg py-4`; link "← Voltar" com texto; `<p id="aviso-data" class="hidden ...">`) e passar o contexto nas rotas. Na edição, `min` = `hoje_iso` só se a reserva não for passada (senão sem `min`).
- [ ] **Step 4:** PASS. **Step 5:** Commit `feat: horário escolhido em lista e calendário sem datas passadas`.

---

### Task 4: Página inicial, cadastro, login e telas do admin

**Files:** Modify `templates/index.html`, `signup.html`, `login.html`, `usuarios.html`, `admin_edit_user.html`, `api/index.py` (`signup`); Test `tests/test_templates.py`, `tests/test_rotas.py`

- [ ] **Step 1: Testes que falham**
  - `test_lista_tem_botoes_com_texto`: render `index.html` com uma reserva do usuário (`display_date="Sábado, 12/12"`) → contém `>Editar<`, `>Cancelar<` e `Cancelar a reserva de Sábado, 12/12?`.
  - `test_nenhum_campo_com_fonte_pequena`: para cada template com campos (signup, login, reservar, editar, admin_edit_user), extrair as tags `<input`/`<select` com regex e afirmar que nenhuma contém `text-xs` ou `text-sm` e que todas (exceto `type="hidden"`) contêm `text-base` ou `text-lg`.
  - `test_sem_textos_minusculos`: nenhum template renderizado contém `text-[9px]`, `text-[10px]` ou `text-[11px]`.
  - `test_cadastro_com_erro_volta_preenchido_sem_senha` (rota): `get_supabase` falso cujo `auth.sign_up` lança `Exception("boom")`; `POST /signup` com nome, sobrenome, email, unidade "305", whatsapp, senhas iguais → 200, HTML contém `value="Maria"` e `<option value="305" selected>` e **não** contém o valor da senha.
  - `test_cadastro_confere_senhas_no_navegador`: render `signup.html` contém `id="aviso-senha"` e `As senhas não são iguais.`
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implementar. `signup` em erro: `render_template('signup.html', unidades=UNIDADES, form=request.form)` (sem redirect); campos usam `value="{{ form.get('nome', '') }}"` etc.; senhas nunca recebem `value`. JS no `signup.html`: no `submit`, se senhas diferentes, mostra `#aviso-senha` e cancela o envio. `index.html`: botões "Editar"/"Cancelar" com texto (`text-base`, `py-3 px-4`), data `text-xl`, "Unidade X" `text-sm text-slate-600`. `usuarios.html`/`admin_edit_user.html`/`login.html`: aplicar as Global Constraints de tamanho e cor.
- [ ] **Step 4:** PASS. **Step 5:** Commit `style: telas mais legíveis, botões com texto e cadastro que não se apaga`.

---

### Task 5: Conferência de layout em larguras de celular

**Files:** Create (scratchpad, não versionado) script que renderiza cada template com dados falsos em HTML estático.

- [ ] **Step 1:** Renderizar `index` (logado, com 3 reservas), `reservar` (admin), `editar` (horário 18:15), `signup` (com erro), `usuarios` para arquivos no scratchpad.
- [ ] **Step 2:** `firefox --headless --no-remote --profile <scratch>/ffprof --window-size=<L>,1400 --screenshot` em L = 320, 360, 414.
- [ ] **Step 3:** Abrir as capturas e conferir: nada vaza horizontalmente, os selects de horário ficam lado a lado com a mesma largura, textos legíveis, botões "Editar"/"Cancelar" cabem na linha. Corrigir e repetir se necessário.
- [ ] **Step 4:** Commit de eventuais correções `style: ajustes de layout no celular`.

---

### Task 6: Documentação + parada

**Files:** Modify `README.md`, `CONTEXTO.md`

- [ ] **Step 1:** README: horário por lista (meia em meia hora), datas com dia da semana, mensagens coloridas.
- [ ] **Step 2:** CONTEXTO.md: mover para "corrigidos" os itens de `min` da data, cor das mensagens, senhas no front, "total de usos" com hoje, exclusão sem 500, unidade ausente; remover recomendação de gunicorn (Vercel não usa `app.run`); CSRF reclassificado como baixo risco (cookie `SameSite=Lax`); registrar pendências ainda abertas (tokens renovados perdidos se a página fechar; chamadas extras por página); "Última atualização".
- [ ] **Step 3:** pytest → PASS. **Step 4:** Commit `docs: atualiza README e CONTEXTO com a nova interface`.
- [ ] **Step 5: PARAR** e pedir ao Julio autorização para o push; depois PR com roteiro de teste no celular.
