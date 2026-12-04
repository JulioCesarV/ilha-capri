from datetime import datetime, timezone, date

import index


def test_hoje_apos_21h_brasilia_ainda_e_o_mesmo_dia():
    # 05/12 01:30 UTC == 04/12 22:30 em Brasília
    assert index.hoje(datetime(2026, 12, 5, 1, 30, tzinfo=timezone.utc)) == date(2026, 12, 4)


def test_hoje_de_manha():
    assert index.hoje(datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)) == date(2026, 12, 4)
