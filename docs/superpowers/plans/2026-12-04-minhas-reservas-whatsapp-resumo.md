# Minhas reservas, aviso no WhatsApp e resumo do mês — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Seção "Minhas reservas" na página inicial, botão "Avisar no WhatsApp" após reservar e página "Resumo do mês" para o admin.

**Architecture:** Funções puras no topo de `api/index.py` (testadas sem banco); rotas só buscam dados e chamam as funções; um partial `templates/_cartao_reserva.html` para o cartão de reserva (usado nas duas listas da página inicial). Mesmo padrão dos PRs #7 e #8.

**Tech Stack:** Flask 3.1, Jinja2, Tailwind via CDN, pytest, Firefox headless.

**Spec:** `docs/superpowers/specs/2026-12-04-minhas-reservas-whatsapp-resumo-design.md`

## Global Constraints

- Sem alteração no banco; sem push/merge sem autorização do Julio; branch `feat/minhas-reservas-whatsapp-resumo`; nunca rodar o app com o `.env`.
- Convenções do PR #8: texto ≥ 14px (nada de `text-xs`/`text-[..px]`), campos ≥ 16px, botões com texto, sucesso verde/erro vermelho; cancelar usa `data-confirmar` + `pedirConfirmacao(this)` (janela `#janela-confirmar`).
- Textos fixos: "Minhas reservas"; "Você não tem reservas marcadas."; "Feita pelo síndico. Para mudar, fale com ele."; "Outros dias reservados"; (sem login) "Dias já reservados"; botão "Avisar no WhatsApp"; mensagem `Reservei a Área Gourmet: {Dia, dd/mm}, das {HH:MM} às {HH:MM} — Unidade {u}.`; "Resumo do mês"; "Reservas no mês"; "Por unidade".
- Meses em português: Janeiro … Dezembro. Mês padrão do resumo = mês de `hoje()`.
- Testes: `venv/bin/python -m pytest -q`.

## Review Focus

1. **Reserva da unidade feita pelo síndico** vista pelo morador: aparece em "Minhas reservas" sem botões e com a nota — teste em Task 2.
2. **Admin na página inicial**: continua vendo Editar/Cancelar em "Outros dias reservados" — teste em Task 2.
3. **Texto do WhatsApp com acentos e "—"** precisa sair codificado na URL (`quote`), senão o link quebra — teste em Task 1.
4. **Resumo com `mes` inválido na URL** (`?mes=lixo`, `?mes=2026-13`) cai no mês atual, sem erro 500 — teste em Task 3.
5. **Virada de ano** na navegação (dezembro → janeiro, janeiro → dezembro) — teste em Task 1.

---

### Task 1: Funções puras

**Files:** Modify `api/index.py`; Test `tests/test_regras.py`

**Interfaces — Produces:**
- `MESES = ["Janeiro", …, "Dezembro"]`
- `separar_reservas(reservas: list[dict], user: dict | None) -> tuple[list, list]` → `(minhas, outras)`; minhas = `unit_number == user["unit_number"]` (só se user com unidade); sem user → `([], reservas)`.
- `texto_aviso_whatsapp(data: date, inicio: str, fim: str, unidade: str) -> str` (texto fixo das Global Constraints, data via `data_por_extenso`).
- `link_whatsapp(texto: str) -> str` → `"https://wa.me/?text=" + urllib.parse.quote(texto)`.
- `ler_mes(valor: str | None, padrao: date) -> tuple[int, int]` → `(ano, mes)` de `"AAAA-MM"`; inválido/ausente → mês de `padrao`.
- `mes_vizinho(ano: int, mes: int, passo: int) -> str` → `"AAAA-MM"` (passo ±1, com virada de ano).
- `resumo_mes(reservas: list[dict], ano: int, mes: int) -> dict` → `{"total": int, "por_unidade": list[tuple[str, int]] (desc por contagem, empate por unidade asc), "lista": list[dict] (só do mês, ordem data+início)}`.

- [ ] **Step 1: Testes que falham**

```python
U101 = {"id": "m1", "unit_number": "101", "is_admin": False}

def test_separar_reservas():
    rs = [{"id": 1, "unit_number": "101"}, {"id": 2, "unit_number": "305"}]
    assert index.separar_reservas(rs, U101) == ([rs[0]], [rs[1]])
    assert index.separar_reservas(rs, None) == ([], rs)
    assert index.separar_reservas(rs, {**U101, "unit_number": None}) == ([], rs)

def test_texto_e_link_whatsapp():
    t = index.texto_aviso_whatsapp(date(2026, 12, 19), "18:00", "22:00", "101")
    assert t == "Reservei a Área Gourmet: Sábado, 19/12, das 18:00 às 22:00 — Unidade 101."
    link = index.link_whatsapp(t)
    assert link.startswith("https://wa.me/?text=Reservei%20a%20%C3%81rea")
    assert " " not in link and "—" not in link

@pytest.mark.parametrize("valor,esperado", [
    ("2026-11", (2026, 11)), (None, (2026, 12)), ("lixo", (2026, 12)),
    ("2026-13", (2026, 12)), ("2026-00", (2026, 12)), ("", (2026, 12)),
])
def test_ler_mes(valor, esperado):
    assert index.ler_mes(valor, date(2026, 12, 4)) == esperado

def test_mes_vizinho_vira_o_ano():
    assert index.mes_vizinho(2026, 12, 1) == "2027-01"
    assert index.mes_vizinho(2027, 1, -1) == "2026-12"
    assert index.mes_vizinho(2026, 6, 1) == "2026-07"

def test_resumo_mes():
    rs = [
        {"reservation_date": "2026-12-19", "start_time": "18:00:00", "unit_number": "101"},
        {"reservation_date": "2026-12-05", "start_time": "09:00:00", "unit_number": "305"},
        {"reservation_date": "2026-12-05", "start_time": "08:00:00", "unit_number": "101"},
        {"reservation_date": "2026-11-28", "start_time": "10:00:00", "unit_number": "202"},
    ]
    r = index.resumo_mes(rs, 2026, 12)
    assert r["total"] == 3
    assert r["por_unidade"] == [("101", 2), ("305", 1)]
    assert [(x["reservation_date"], x["start_time"]) for x in r["lista"]] == [
        ("2026-12-05", "08:00:00"), ("2026-12-05", "09:00:00"), ("2026-12-19", "18:00:00")]
    assert index.resumo_mes([], 2026, 12) == {"total": 0, "por_unidade": [], "lista": []}
```

- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** PASS. **Step 5:** Commit `feat: funções de minhas reservas, aviso no WhatsApp e resumo do mês`.

---

### Task 2: Página inicial — "Minhas reservas" + botão do WhatsApp

**Files:** Create `templates/_cartao_reserva.html`; Modify `templates/index.html`, `api/index.py` (`index`, `reservar`); Test `tests/test_templates.py`, `tests/test_rotas.py`

**Interfaces — Consumes:** `separar_reservas`, `texto_aviso_whatsapp`, `link_whatsapp`. **Produces:** `index.html` recebe `minhas`, `outras`, `user`, `aviso_whatsapp` (str | None). Sessão: `session["aviso_whatsapp"]` gravado em `reservar` após o insert e consumido com `session.pop` em `index`.

Cartão (`_cartao_reserva.html`, variáveis `r`, `user`): data/horário/unidade como hoje; se `user.is_admin or user.id == r.user_id` → botões Editar/Cancelar (com `data-confirmar`); senão, se for da unidade do usuário (`r.unit_number == user.unit_number`) → nota "Feita pelo síndico. Para mudar, fale com ele." (`text-base text-slate-600`).

- [ ] **Step 1: Testes que falham** (renderização com `user=U101`):
  - `test_minhas_reservas_aparecem_primeiro`: `minhas=[r101 (user_id m1)]`, `outras=[r305]` → "Minhas reservas" antes de "Outros dias reservados"; "Unidade 101" antes de "Unidade 305"; html contém exatamente 1 `>Cancelar<`.
  - `test_reserva_feita_pelo_sindico`: `minhas=[r101 com user_id "a1"]` → contém "Feita pelo síndico. Para mudar, fale com ele." e não contém `>Cancelar<`.
  - `test_sem_minhas_reservas`: `minhas=[]` → "Você não tem reservas marcadas."
  - `test_sem_login_lista_completa`: `user=None`, `minhas=[]`, `outras=[r101, r305]` → "Dias já reservados", sem "Minhas reservas".
  - `test_admin_ve_botoes_nas_outras`: `user=admin(407)`, `outras=[r305 user_id x]` → contém `>Cancelar<`.
  - `test_botao_whatsapp`: `aviso_whatsapp="https://wa.me/?text=abc"` → contém `href="https://wa.me/?text=abc"` e "Avisar no WhatsApp"; sem `aviso_whatsapp` → não contém "Avisar no WhatsApp".
  - Rota `test_reserva_criada_oferece_aviso_uma_vez`: banco falso que aceita insert; `before_request` com morador 101; `verificar_conflito` → False; `POST /reservar` (2099-12-14, 18:00, 22:00) → sessão contém `aviso_whatsapp` com `wa.me`; depois `GET /` (banco falso retornando `[]`) mostra "Avisar no WhatsApp" e a sessão fica sem a chave.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implementar: `index` chama `separar_reservas(res.data, user)` e passa `aviso_whatsapp=session.pop("aviso_whatsapp", None)`; `reservar` grava `session["aviso_whatsapp"] = link_whatsapp(texto_aviso_whatsapp(dados["data_obj"], inicio, fim, unidade))` após o insert. Template: botão do WhatsApp logo abaixo das mensagens (verde, ícone, `target="_blank" rel="noopener"`, `text-lg`); seção "Minhas reservas" (só logado) entre "+ Nova Reserva" e a lista; lista de baixo com título "Outros dias reservados" (logado) ou "Dias já reservados" (sem login); mensagem vazia da lista de baixo: "Nenhuma outra reserva para os próximos dias."; manter a janela `#janela-confirmar`.
- [ ] **Step 4:** PASS (atualizar os testes antigos de `index.html` para `minhas`/`outras`). **Step 5:** Commit `feat: minhas reservas no topo e botão para avisar no WhatsApp`.

---

### Task 3: Resumo do mês (admin)

**Files:** Create `templates/resumo.html`; Modify `api/index.py` (rota `/admin/resumo`), `templates/index.html` (botão do admin); Test `tests/test_templates.py`, `tests/test_rotas.py`

**Interfaces — Consumes:** `ler_mes`, `mes_vizinho`, `resumo_mes`, `data_por_extenso`, `MESES`. **Produces:** rota `admin_resumo()` em `GET /admin/resumo`; template recebe `resumo`, `titulo` (ex.: "Dezembro de 2026"), `anterior`, `proximo` ("AAAA-MM"), `user`.

- [ ] **Step 1: Testes que falham**
  - Rota `test_resumo_so_para_admin`: morador → 302.
  - Rota `test_resumo_mes_invalido_usa_o_atual`: admin, `hoje` → 2026-12-04, banco falso com reservas de dez/2026 e nov/2026; `GET /admin/resumo?mes=lixo` → 200, contém "Dezembro de 2026", `?mes=2026-11` e `?mes=2027-01` nos links, "Reservas no mês".
  - Template `test_resumo_lista_e_contagem`: render com `resumo_mes(...)` de 3 reservas → contém "Por unidade", "Unidade 101", "2 reservas", "Sábado, 05/12".
  - Template `test_resumo_vazio`: total 0 → "Nenhuma reserva neste mês."
  - Template `test_admin_ve_botao_resumo`: `index.html` com admin → `href="/admin/resumo"` e "Resumo do mês".
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implementar. Rota: exige admin; busca reservas com `reservation_date` entre o 1º e o último dia do mês (`gte`/`lte`), em `try/except` (falha → flash de erro e lista vazia); `resumo_mes`; formatação de cada item (`display_date`, `display_start`, `display_end`). Template no estilo de `usuarios.html` ("← Voltar", título "Resumo do mês", navegação com dois links grandes `← {mês anterior}` / `{próximo mês} →` em grade de 2 colunas, cartão com total em destaque, cartão "Por unidade" com linhas "Unidade X — N reserva(s)", lista de reservas). Página inicial do admin: grade de 2 colunas com "Gerenciar Moradores" e "Resumo do mês".
- [ ] **Step 4:** PASS. **Step 5:** Commit `feat: resumo do mês para o síndico`.

---

### Task 4: Layout no celular + documentação + parada

- [ ] **Step 1:** Renderizar index (morador com 1 reserva própria, 1 feita pelo síndico, 2 de outras + botão do WhatsApp), index do admin, resumo; capturas no Firefox em 320px; conferir que nada vaza e os dois botões do admin cabem lado a lado (senão empilhar). Ajustar e commitar `style: ajustes de layout no celular` se necessário.
- [ ] **Step 2:** README (funcionalidades novas) e CONTEXTO.md (decisões: "Minhas reservas" por unidade, aviso via `wa.me/?text=`, resumo do mês; remover dos "Recomendações" o item 1 e o "Painel de admin com relatórios" atendido; histórico com linha "(a definir)"). Commit `docs: atualiza README e CONTEXTO com as novas funcionalidades`.
- [ ] **Step 3:** pytest → PASS. **PARAR** e pedir autorização para o push e o PR.
