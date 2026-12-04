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
    assert "formatTime" not in html and "conferirData" in html


def test_nova_reserva_tem_horarios_por_lista():
    html = renderizar("reservar.html", user={"is_admin": False, "unit_number": "101"}, **CTX)
    assert '<select id="inicio" name="inicio"' in html and '<select id="fim" name="fim"' in html
    assert '<option value="21:30">' in html and '<option value="22:00">' in html
    assert 'type="text"' not in html and 'min="2026-12-04"' in html
    assert 'onchange="conferirData(this)"' in html and 'id="aviso-data"' in html and 'id="aviso-data-passada"' in html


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


import re

RESERVA_DO_USUARIO = {"id": 1, "user_id": "m1", "unit_number": "101",
                      "display_date": "Sábado, 12/12", "display_start": "18:00", "display_end": "22:00"}
PERFIL = {"id": "x", "full_name": "Maria Silva", "email": "m@a", "whatsapp": "11999999999",
          "unit_number": "101", "is_admin": False, "is_blocked": False,
          "total_uses": 2, "last_use": "Sábado, 28/11", "wa_link": "https://wa.me/5511999999999"}


def _todas_as_telas():
    r = {"reservation_date": "2026-12-12", "start_time": "18:00:00", "end_time": "22:00:00", "unit_number": "101"}
    morador = {"id": "m1", "is_admin": False, "unit_number": "101"}
    return {
        "signup.html": renderizar("signup.html", unidades=index.UNIDADES),
        "login.html": renderizar("login.html"),
        "reservar.html": renderizar("reservar.html", user={**morador, "is_admin": True}, **CTX),
        "editar.html": renderizar("editar.html", r=r, user=morador, **CTX),
        "admin_edit_user.html": renderizar("admin_edit_user.html", u=PERFIL, current_user={"id": "y"}, unidades=index.UNIDADES),
        "index.html": renderizar("index.html", minhas=[RESERVA_DO_USUARIO], outras=[], user=morador),
        "usuarios.html": renderizar("usuarios.html", profiles=[PERFIL], user={"id": "a", "is_admin": True}),
    }


def test_lista_tem_botoes_com_texto():
    html = _todas_as_telas()["index.html"]
    assert ">Editar<" in html and ">Cancelar<" in html
    assert 'data-confirmar="Cancelar a reserva de Sábado, 12/12?"' in html


def test_confirmacao_usa_janela_do_sistema():
    html = _todas_as_telas()["index.html"]
    assert '<dialog id="janela-confirmar"' in html
    assert "Sim, cancelar a reserva" in html and "Não, manter a reserva" in html
    assert 'onsubmit="return pedirConfirmacao(this)"' in html
    assert 'onsubmit="return confirm' not in html  # o botão não abre mais a caixa nativa


def test_nenhum_campo_com_fonte_pequena():
    for nome, html in _todas_as_telas().items():
        for tag in re.findall(r"<(?:input|select)\b[^>]*>", html):
            if 'type="hidden"' in tag:
                continue
            assert "text-xs" not in tag and "text-sm" not in tag, (nome, tag)
            assert "text-base" in tag or "text-lg" in tag, (nome, tag)


def test_sem_textos_minusculos():
    for nome, html in _todas_as_telas().items():
        for minusculo in ("text-[9px]", "text-[10px]", "text-[11px]", "text-xs"):
            assert minusculo not in html, (nome, minusculo)


def test_cadastro_confere_senhas_no_navegador():
    html = renderizar("signup.html", unidades=index.UNIDADES)
    assert 'id="aviso-senha"' in html and "As senhas não são iguais." in html


def test_campo_de_data_orienta_no_iphone():
    html = renderizar("reservar.html", user={"is_admin": False, "unit_number": "101"}, **CTX)
    assert "toque para escolher" in html.lower()
    assert "::-webkit-date-and-time-value" in html and "text-align: left" in html


def test_nova_reserva_volta_com_escolhas():
    html = renderizar("reservar.html", user={"is_admin": True, "unit_number": "407"},
                      form={"data": "2026-12-12", "inicio": "18:00", "fim": "22:00", "unidade": "101"}, **CTX)
    assert 'value="2026-12-12"' in html
    assert '<option value="18:00" selected>' in html and '<option value="22:00" selected>' in html
    assert '<option value="101" selected>' in html


def test_horario_antigo_aparece_na_ordem():
    r = {"reservation_date": "2026-12-12", "start_time": "18:15:00", "end_time": "21:45:00", "unit_number": "101"}
    html = renderizar("editar.html", r=r, user={"is_admin": False, "unit_number": "101"}, **CTX)
    inicio = html[html.index('name="inicio"'):html.index('name="fim"')]
    assert inicio.index('value="18:00"') < inicio.index('value="18:15"') < inicio.index('value="18:30"')


def test_edicao_volta_com_escolhas():
    r = {"reservation_date": "2026-12-12", "start_time": "18:00:00", "end_time": "22:00:00", "unit_number": "101"}
    html = renderizar("editar.html", r=r, user={"is_admin": False, "unit_number": "101"},
                      form={"data": "2026-12-19", "inicio": "10:00", "fim": "12:00"}, **CTX)
    assert 'value="2026-12-19"' in html
    assert '<option value="10:00" selected>' in html and '<option value="12:00" selected>' in html


def test_confirmacao_de_cancelar_resiste_a_apostrofo():
    reserva = {**RESERVA_DO_USUARIO, "display_date": "D'Ávila"}
    html = renderizar("index.html", minhas=[reserva], outras=[], user={"id": "m1", "is_admin": False, "unit_number": "101"})
    assert 'data-confirmar="Cancelar a reserva de D&#39;Ávila?"' in html


M101 = {"id": "m1", "is_admin": False, "unit_number": "101"}
ADMIN407 = {"id": "a1", "is_admin": True, "unit_number": "407"}


def _r(id_, unidade, user_id, dia="Sábado, 19/12"):
    return {"id": id_, "user_id": user_id, "unit_number": unidade,
            "display_date": dia, "display_start": "18:00", "display_end": "22:00"}


def test_minhas_reservas_aparecem_primeiro():
    html = renderizar("index.html", minhas=[_r(1, "101", "m1")], outras=[_r(2, "305", "x")], user=M101)
    assert html.index("Minhas reservas") < html.index("Outros dias reservados")
    assert html.index("Unidade 101") < html.index("Unidade 305")
    assert html.count(">Cancelar<") == 1


def test_reserva_feita_pelo_sindico():
    html = renderizar("index.html", minhas=[{**_r(1, "101", "a1"), "feita_pelo_sindico": True}], outras=[], user=M101)
    assert "Feita pelo síndico. Para mudar, fale com ele." in html
    assert ">Cancelar<" not in html


def test_sem_minhas_reservas():
    html = renderizar("index.html", minhas=[], outras=[], user=M101)
    assert "Você não tem reservas marcadas." in html


def test_sem_login_lista_completa():
    html = renderizar("index.html", minhas=[], outras=[_r(1, "101", "m1"), _r(2, "305", "x")], user=None)
    assert "Dias já reservados" in html and "Minhas reservas" not in html
    assert "Unidade 101" in html and "Unidade 305" in html


def test_admin_ve_botoes_nas_outras():
    html = renderizar("index.html", minhas=[], outras=[_r(2, "305", "x")], user=ADMIN407)
    assert ">Cancelar<" in html and "Feita pelo síndico" not in html


def test_botao_whatsapp():
    html = renderizar("index.html", minhas=[], outras=[], user=M101, aviso_whatsapp="https://wa.me/?text=abc")
    assert 'href="https://wa.me/?text=abc"' in html and "Avisar no WhatsApp" in html
    html = renderizar("index.html", minhas=[], outras=[], user=M101)
    assert "Avisar no WhatsApp" not in html


def _ctx_resumo(reservas):
    from datetime import datetime
    r = index.resumo_mes(reservas, 2026, 12)
    for x in r["lista"]:
        x["display_date"] = index.data_por_extenso(datetime.strptime(x["reservation_date"], "%Y-%m-%d").date())
        x["display_start"], x["display_end"] = x["start_time"][:5], x["end_time"][:5]
    return dict(resumo=r, titulo="Dezembro de 2026", anterior="2026-11", proximo="2027-01",
                titulo_anterior="Novembro", titulo_proximo="Janeiro", user=ADMIN407)


def test_resumo_lista_e_contagem():
    rs = [{"unit_number": "101", "reservation_date": "2026-12-05", "start_time": "08:00:00", "end_time": "12:00:00"},
          {"unit_number": "101", "reservation_date": "2026-12-19", "start_time": "18:00:00", "end_time": "22:00:00"},
          {"unit_number": "305", "reservation_date": "2026-12-05", "start_time": "13:00:00", "end_time": "15:00:00"}]
    html = renderizar("resumo.html", **_ctx_resumo(rs))
    assert "Por unidade" in html and "Unidade 101" in html and "2 reservas" in html and "1 reserva<" in html
    assert "Sábado, 05/12" in html and "Dezembro de 2026" in html


def test_resumo_vazio():
    html = renderizar("resumo.html", **_ctx_resumo([]))
    assert "Nenhuma reserva neste mês." in html


def test_admin_ve_botao_resumo():
    html = renderizar("index.html", minhas=[], outras=[], user=ADMIN407)
    assert 'href="/admin/resumo"' in html and "Resumo do mês" in html


def test_reserva_feita_por_outra_conta_da_unidade():
    html = renderizar("index.html", minhas=[_r(1, "101", "esposa")], outras=[], user=M101)
    assert "Feita por outra pessoa da sua unidade. Para mudar, fale com ela." in html
    assert "síndico" not in html and ">Cancelar<" not in html


def test_admin_sem_unidade_nao_ve_minhas_reservas():
    admin = {**ADMIN407, "unit_number": None}
    html = renderizar("index.html", minhas=[], outras=[_r(2, "305", "x")], user=admin)
    assert "Minhas reservas" not in html and "Dias já reservados" in html


def test_cartao_sem_unidade_nao_mostra_nota():
    sem_unidade = {"id": "z", "is_admin": False, "unit_number": None}
    html = renderizar("index.html", minhas=[], outras=[{**_r(2, None, "x")}], user=sem_unidade)
    assert "Feita por" not in html
