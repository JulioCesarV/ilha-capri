from datetime import datetime, timezone, date

import index


def test_hoje_apos_21h_brasilia_ainda_e_o_mesmo_dia():
    # 05/12 01:30 UTC == 04/12 22:30 em Brasília
    assert index.hoje(datetime(2026, 12, 5, 1, 30, tzinfo=timezone.utc)) == date(2026, 12, 4)


def test_hoje_de_manha():
    assert index.hoje(datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)) == date(2026, 12, 4)


import pytest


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
    assert ok["data"] == "2026-12-05" and ok["data_obj"] == date(2026, 12, 5)


def test_reserva_para_hoje_e_aceita():
    assert index.validar_reserva("2026-12-04", "19:00", "22:00", HOJE)[1] is None


@pytest.mark.parametrize("data,ini,fim,trecho", [
    ("lixo", "10:00", "12:00", "Data inválida"),
    (None, "10:00", "12:00", "Data inválida"),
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


def test_unidades():
    assert len(index.UNIDADES) == 32
    assert index.UNIDADES[0] == "101" and index.UNIDADES[-1] == "408"
    assert "109" not in index.UNIDADES and "500" not in index.UNIDADES


def test_unidade_permitida():
    assert index.unidade_permitida("305")
    assert not index.unidade_permitida("Apto 101")
    assert not index.unidade_permitida("")
    assert not index.unidade_permitida(None)
    assert index.unidade_permitida("Apto 101", extras=("Apto 101",))


def test_extras_vazios_nao_liberam_valor_vazio():
    assert not index.unidade_permitida("", extras=(None, ""))


def test_mensagens_de_cadastro():
    assert "já está cadastrado" in index.mensagem_erro_cadastro(Exception("User already registered"))
    assert "6 caracteres" in index.mensagem_erro_cadastro(Exception("Password should be at least 6 characters"))
    assert "Não foi possível" in index.mensagem_erro_cadastro(Exception("boom"))


MORADOR = {"id": "m1", "unit_number": "101", "is_admin": False}
ADMIN = {"id": "a1", "unit_number": "407", "is_admin": True}


def test_morador_nao_escolhe_unidade():
    assert index.unidade_da_reserva(MORADOR, "305") == "101"
    assert index.unidade_da_reserva(MORADOR, None) == "101"


def test_admin_escolhe_unidade():
    assert index.unidade_da_reserva(ADMIN, "101") == "101"
    assert index.unidade_da_reserva(ADMIN, "999") is None


def test_admin_com_unidade_legada():
    admin = {**ADMIN, "unit_number": "Apto 407"}
    assert index.unidade_da_reserva(admin, "Apto 407") == "Apto 407"
    assert index.unidade_da_reserva(ADMIN, "101A", unidade_atual="101A") == "101A"


SAB = date(2026, 12, 12)


def r(id_, iso):
    return {"id": id_, "reservation_date": iso}


def test_reserva_feita_pelo_admin_conta_para_a_unidade():
    # a linha veio da busca por unit_number; quem criou não importa
    assert index.sabado_em_conflito(SAB, [r(1, "2026-12-05")]) == "05/12/2026"


def test_intervalos_entre_sabados():
    assert index.sabado_em_conflito(SAB, [r(1, "2026-11-28")]) == "28/11/2026"  # 14 dias
    assert index.sabado_em_conflito(SAB, [r(1, "2026-11-21")]) is None          # 21 dias
    assert index.sabado_em_conflito(SAB, [r(1, "2026-12-26")]) == "26/12/2026"  # futuro


def test_ignora_dias_de_semana_e_a_propria_reserva():
    assert index.sabado_em_conflito(SAB, [r(1, "2026-12-10")]) is None
    assert index.sabado_em_conflito(SAB, [r(7, "2026-12-05")], reserva_id_atual="7") is None


def test_reserva_excluida_nao_conta():
    assert index.sabado_em_conflito(SAB, []) is None


@pytest.mark.parametrize("entrada", ["²", "١٨", "1²:00", "١٨:٠٠"])
def test_digitos_nao_ascii_sao_recusados_sem_erro(entrada):
    assert index.normalizar_hora(entrada) is None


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


def test_texto_whatsapp_reserva_para_outra_unidade():
    t = index.texto_aviso_whatsapp(date(2026, 12, 19), "18:00", "22:00", "203", para_outra_unidade=True)
    assert t == "Reservei a Área Gourmet para a Unidade 203: Sábado, 19/12, das 18:00 às 22:00."


def test_nome_do_mes_com_ano_so_na_virada():
    assert index.nome_mes_vizinho("2026-11", 2026) == "Novembro"
    assert index.nome_mes_vizinho("2027-01", 2026) == "Janeiro de 2027"
    assert index.nome_mes_vizinho("2025-12", 2026) == "Dezembro de 2025"
