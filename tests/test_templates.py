import index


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
