import index


class Resp:
    def __init__(self, data):
        self.data = data


class Consulta:
    """Imita db.table(...).select(...).eq(...).maybe_single().execute()."""
    def __init__(self, data=None):
        self._data = data

    def __getattr__(self, nome):
        return lambda *a, **k: self

    def execute(self):
        return Resp(self._data)


class DbVazio:
    def table(self, nome):
        return Consulta(None)


def test_rota_de_excluir_morador_removida():
    regras = {r.rule for r in index.app.url_map.iter_rules()}
    assert "/admin/usuario/delete/<id>" not in regras


def _cliente_admin(monkeypatch):
    monkeypatch.setattr(index, "get_supabase", lambda: DbVazio())
    admin = {"id": "a1", "is_admin": True, "unit_number": "407"}
    monkeypatch.setitem(index.app.before_request_funcs, None,
                        [lambda: setattr(index.g, "user", admin)])
    return index.app.test_client()


def test_bloquear_morador_inexistente_nao_quebra(monkeypatch):
    resp = _cliente_admin(monkeypatch).post("/admin/usuario/toggle_block/nao-existe", follow_redirects=False)
    assert resp.status_code == 302


def test_editar_morador_inexistente_nao_quebra(monkeypatch):
    resp = _cliente_admin(monkeypatch).get("/admin/usuario/editar/nao-existe")
    assert resp.status_code == 302


def test_salvar_morador_inexistente_avisa_e_nao_diz_atualizado(monkeypatch):
    cliente = _cliente_admin(monkeypatch)
    resp = cliente.post("/admin/usuario/editar/nao-existe", data={"unidade": "101", "nome": "X"})
    assert resp.status_code == 302
    with cliente.session_transaction() as s:
        mensagens = [m for _, m in s.get("_flashes", [])]
    assert any("Morador não encontrado" in m for m in mensagens)
    assert not any("atualizado" in m for m in mensagens)


def test_salvar_morador_com_id_invalido_nao_quebra(monkeypatch):
    class DbComErro:
        def table(self, nome):
            raise RuntimeError("22P02 invalid input syntax for type uuid")
    cliente = _cliente_admin(monkeypatch)
    monkeypatch.setattr(index, "get_supabase", lambda: DbComErro())
    resp = cliente.post("/admin/usuario/editar/xyz", data={"unidade": "101"})
    assert resp.status_code == 302


def test_excluir_reserva_com_banco_falhando_nao_quebra(monkeypatch):
    class Excluir(Consulta):
        def delete(self, *a, **k):
            raise RuntimeError("banco caiu")

    class Db:
        def table(self, nome):
            return Excluir({"id": 1, "unit_number": "101", "user_id": "m1"})

    morador = {"id": "m1", "is_admin": False, "unit_number": "101"}
    monkeypatch.setattr(index, "get_supabase", lambda: Db())
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", morador)])
    cliente = index.app.test_client()
    resp = cliente.post("/delete/1")
    assert resp.status_code == 302
    with cliente.session_transaction() as s:
        mensagens = [m for _, m in s.get("_flashes", [])]
    assert any("Não foi possível cancelar" in m for m in mensagens)


def test_reservar_usa_hoje_de_brasilia(monkeypatch):
    from datetime import date
    morador = {"id": "m1", "is_admin": False, "unit_number": "101"}
    monkeypatch.setattr(index, "hoje", lambda *a: date(2026, 12, 4))
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", morador)])
    html = index.app.test_client().get("/reservar").get_data(as_text=True)
    assert 'min="2026-12-04"' in html


def test_cadastro_com_erro_volta_preenchido_sem_senha(monkeypatch):
    class Auth:
        def sign_up(self, dados):
            raise Exception("boom")

    class Db:
        auth = Auth()

    monkeypatch.setattr(index, "get_supabase", lambda: Db())
    monkeypatch.setitem(index.app.before_request_funcs, None, [])
    html = index.app.test_client().post("/signup", data={
        "nome": "Maria", "sobrenome": "Silva", "email": "maria@exemplo.com", "unidade": "305",
        "whatsapp": "11999999999", "password": "segredo123", "confirm_password": "segredo123",
    }).get_data(as_text=True)
    assert 'value="Maria"' in html and 'value="maria@exemplo.com"' in html
    assert '<option value="305" selected>' in html
    assert "segredo123" not in html
    assert "Não foi possível criar a conta" in html


def test_reserva_com_erro_nao_apaga_o_que_foi_escolhido(monkeypatch):
    morador = {"id": "m1", "is_admin": False, "unit_number": "101"}
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", morador)])
    monkeypatch.setattr(index, "verificar_conflito", lambda *a, **k: True)  # horário ocupado
    resp = index.app.test_client().post("/reservar", data={"data": "2099-12-14", "inicio": "18:00", "fim": "22:00"})
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200 and "já está ocupado" in html
    assert 'value="2099-12-14"' in html and '<option value="18:00" selected>' in html


def test_edicao_com_erro_nao_apaga_o_que_foi_escolhido(monkeypatch):
    reserva = {"id": 5, "user_id": "m1", "unit_number": "101", "reservation_date": "2099-12-12",
               "start_time": "18:00:00", "end_time": "22:00:00"}

    class Db:
        def table(self, nome):
            return Consulta(reserva)

    morador = {"id": "m1", "is_admin": False, "unit_number": "101"}
    monkeypatch.setattr(index, "get_supabase", lambda: Db())
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", morador)])
    monkeypatch.setattr(index, "verificar_conflito", lambda *a, **k: True)
    resp = index.app.test_client().post("/editar/5", data={"data": "2099-12-14", "inicio": "10:00", "fim": "12:00"})
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200 and "Conflito de horário" in html
    assert 'value="2099-12-14"' in html and '<option value="10:00" selected>' in html


def test_reserva_criada_oferece_aviso_uma_vez(monkeypatch):
    class Db:
        def table(self, nome):
            return Consulta([])

    morador = {"id": "m1", "is_admin": False, "unit_number": "101"}
    monkeypatch.setattr(index, "get_supabase", lambda: Db())
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", morador)])
    monkeypatch.setattr(index, "verificar_conflito", lambda *a, **k: False)
    cliente = index.app.test_client()
    resp = cliente.post("/reservar", data={"data": "2099-12-14", "inicio": "18:00", "fim": "22:00"})
    assert resp.status_code == 302
    with cliente.session_transaction() as s:
        assert "wa.me/?text=" in s["aviso_whatsapp"]
        assert "Unidade%20101" in s["aviso_whatsapp"]
    html = cliente.get("/").get_data(as_text=True)
    assert "Avisar no WhatsApp" in html
    with cliente.session_transaction() as s:
        assert "aviso_whatsapp" not in s


RESERVAS_DEZ_NOV = [
    {"id": 1, "user_id": "m1", "unit_number": "101", "reservation_date": "2026-12-05", "start_time": "08:00:00", "end_time": "12:00:00"},
    {"id": 2, "user_id": "m1", "unit_number": "101", "reservation_date": "2026-12-19", "start_time": "18:00:00", "end_time": "22:00:00"},
    {"id": 3, "user_id": "x", "unit_number": "305", "reservation_date": "2026-12-05", "start_time": "13:00:00", "end_time": "15:00:00"},
    {"id": 4, "user_id": "y", "unit_number": "202", "reservation_date": "2026-11-28", "start_time": "10:00:00", "end_time": "12:00:00"},
]


def test_resumo_so_para_admin(monkeypatch):
    morador = {"id": "m1", "is_admin": False, "unit_number": "101"}
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", morador)])
    assert index.app.test_client().get("/admin/resumo").status_code == 302


def test_resumo_mes_invalido_usa_o_atual(monkeypatch):
    from datetime import date

    class Db:
        def table(self, nome):
            return Consulta(RESERVAS_DEZ_NOV)

    admin = {"id": "a1", "is_admin": True, "unit_number": "407"}
    monkeypatch.setattr(index, "get_supabase", lambda: Db())
    monkeypatch.setattr(index, "hoje", lambda *a: date(2026, 12, 4))
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", admin)])
    resp = index.app.test_client().get("/admin/resumo?mes=lixo")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "Dezembro de 2026" in html and "Reservas no mês" in html
    assert "?mes=2026-11" in html and "?mes=2027-01" in html
    assert "Unidade 202" not in html  # reserva de novembro não entra


def test_resumo_com_banco_falhando_nao_quebra(monkeypatch):
    class Db:
        def table(self, nome):
            raise RuntimeError("banco caiu")

    admin = {"id": "a1", "is_admin": True, "unit_number": "407"}
    monkeypatch.setattr(index, "get_supabase", lambda: Db())
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", admin)])
    resp = index.app.test_client().get("/admin/resumo")
    assert resp.status_code == 200 and "Não foi possível carregar" in resp.get_data(as_text=True)


def test_pagina_inicial_marca_reservas_do_sindico(monkeypatch):
    reservas = [
        {"id": 1, "user_id": "a1", "unit_number": "101", "reservation_date": "2099-12-12", "start_time": "18:00:00", "end_time": "22:00:00"},
        {"id": 2, "user_id": "esposa", "unit_number": "101", "reservation_date": "2099-12-19", "start_time": "18:00:00", "end_time": "22:00:00"},
    ]

    class Db:
        def table(self, nome):
            return Consulta([{"id": "a1"}] if nome == "profiles" else reservas)

    morador = {"id": "m1", "is_admin": False, "unit_number": "101"}
    monkeypatch.setattr(index, "get_supabase", lambda: Db())
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", morador)])
    html = index.app.test_client().get("/").get_data(as_text=True)
    assert html.count("Feita pelo síndico") == 1
    assert html.count("Feita por outra pessoa da sua unidade") == 1


def test_pagina_inicial_sem_acesso_aos_admins_usa_texto_neutro(monkeypatch):
    reservas = [{"id": 1, "user_id": "a1", "unit_number": "101", "reservation_date": "2099-12-12",
                 "start_time": "18:00:00", "end_time": "22:00:00"}]

    class Db:
        def table(self, nome):
            if nome == "profiles":
                raise RuntimeError("RLS")
            return Consulta(reservas)

    morador = {"id": "m1", "is_admin": False, "unit_number": "101"}
    monkeypatch.setattr(index, "get_supabase", lambda: Db())
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", morador)])
    resp = index.app.test_client().get("/")
    assert resp.status_code == 200 and "Feita por outra pessoa da sua unidade" in resp.get_data(as_text=True)


def test_admin_reservando_para_outra_unidade_avisa_a_unidade(monkeypatch):
    class Db:
        def table(self, nome):
            return Consulta([])

    admin = {"id": "a1", "is_admin": True, "unit_number": "407"}
    monkeypatch.setattr(index, "get_supabase", lambda: Db())
    monkeypatch.setitem(index.app.before_request_funcs, None, [lambda: setattr(index.g, "user", admin)])
    monkeypatch.setattr(index, "verificar_conflito", lambda *a, **k: False)
    cliente = index.app.test_client()
    cliente.post("/reservar", data={"data": "2099-12-14", "inicio": "18:00", "fim": "22:00", "unidade": "203"})
    with cliente.session_transaction() as s:
        assert "para%20a%20Unidade%20203" in s["aviso_whatsapp"]
