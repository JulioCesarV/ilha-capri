import index


CTX = dict(unidades=index.UNIDADES, horarios_inicio=index.HORARIOS_INICIO,
           horarios_fim=index.HORARIOS_FIM, hoje_iso="2026-12-04")


def renderizar(nome, **ctx):
    with index.app.test_request_context():
        return index.app.jinja_env.get_template(nome).render(**ctx)


def test_cadastro_mostra_as_32_unidades():
    html = renderizar("signup.html", unidades=index.UNIDADES)
    assert html.count('<option value="1') + html.count('<option value="2') + \
        html.count('<option value="3') + html.count('<option value="4') == 32


def test_edicao_de_morador_preserva_unidade_fora_da_lista():
    u = {"id": "x", "full_name": "A", "email": "a@a", "whatsapp": "", "unit_number": "Apto 101", "is_admin": False}
    html = renderizar("admin_edit_user.html", u=u, current_user={"id": "y"}, unidades=index.UNIDADES)
    assert '<option value="Apto 101" selected>Apto 101 (fora da lista)</option>' in html


def test_edicao_de_morador_seleciona_unidade_atual():
    u = {"id": "x", "full_name": "A", "email": "a@a", "whatsapp": "", "unit_number": "305", "is_admin": False}
    html = renderizar("admin_edit_user.html", u=u, current_user={"id": "y"}, unidades=index.UNIDADES)
    assert '<option value="305" selected>' in html and "fora da lista" not in html


def test_nova_reserva_admin_ve_unidade_com_a_dele_selecionada():
    html = renderizar("reservar.html", user={"is_admin": True, "unit_number": "407"}, **{**CTX})
    assert 'name="unidade"' in html and '<option value="407" selected>' in html


def test_nova_reserva_morador_nao_ve_unidade():
    html = renderizar("reservar.html", user={"is_admin": False, "unit_number": "101"}, **CTX)
    assert 'name="unidade"' not in html


def test_editar_admin_preserva_unidade_legada_da_reserva():
    r = {"reservation_date": "2026-12-05", "start_time": "10:00:00", "end_time": "12:00:00", "unit_number": "101A"}
    html = renderizar("editar.html", r=r, user={"is_admin": True, "unit_number": "407"}, **{**CTX})
    assert '<option value="101A" selected>' in html


def test_mensagens_de_sucesso_verde_e_erro_vermelho():
    from flask import flash
    with index.app.test_request_context():
        flash("✅ Reserva realizada!")
        flash("⚠️ Erro: x")
        html = index.app.jinja_env.get_template("login.html").render()
    verde = html.index("bg-green-")
    vermelho = html.index("bg-red-")
    assert verde < html.index("Reserva realizada") < vermelho < html.index("Erro: x")


def test_base_sem_js_de_digitar_hora_e_com_aviso_de_domingo():
    html = renderizar("login.html")
    assert "formatTime" not in html and "avisarDomingo" in html


def test_nova_reserva_tem_horarios_por_lista():
    html = renderizar("reservar.html", user={"is_admin": False, "unit_number": "101"}, **CTX)
    assert '<select id="inicio" name="inicio"' in html and '<select id="fim" name="fim"' in html
    assert '<option value="21:30">' in html and '<option value="22:00">' in html
    assert 'type="text"' not in html and 'min="2026-12-04"' in html
    assert 'onchange="avisarDomingo(this)"' in html and 'id="aviso-data"' in html


def test_edicao_preserva_horario_fora_da_grade():
    r = {"reservation_date": "2026-12-12", "start_time": "18:15:00", "end_time": "21:45:00", "unit_number": "101"}
    html = renderizar("editar.html", r=r, user={"is_admin": False, "unit_number": "101"}, **CTX)
    assert '<option value="18:15" selected>' in html and '<option value="21:45" selected>' in html


def test_edicao_seleciona_horario_da_grade():
    r = {"reservation_date": "2026-12-12", "start_time": "18:00:00", "end_time": "22:00:00", "unit_number": "101"}
    html = renderizar("editar.html", r=r, user={"is_admin": False, "unit_number": "101"}, **CTX)
    assert '<option value="18:00" selected>' in html and html.count("selected>") == 2


def test_edicao_de_reserva_passada_nao_tem_min():
    r = {"reservation_date": "2026-11-28", "start_time": "18:00:00", "end_time": "22:00:00", "unit_number": "101"}
    html = renderizar("editar.html", r=r, user={"is_admin": False, "unit_number": "101"}, **CTX)
    assert 'min="' not in html


def test_admin_sem_unidade_ve_escolha():
    html = renderizar("reservar.html", user={"is_admin": True, "unit_number": None}, **CTX)
    assert '<option value="" disabled selected>Escolha a unidade</option>' in html
