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
