import index


class U:  # imita a resposta do supabase
    def __init__(self, **kw):
        self.__dict__.update(kw)


class AuthFalso:
    def __init__(self, validos=(), refresh_ok=None):
        self.validos, self.refresh_ok = set(validos), refresh_ok

    def get_user(self, jwt):
        if jwt in self.validos:
            return U(user=U(id="u1"))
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


def test_sair_aparece_so_com_usuario_logado():
    with index.app.test_request_context():
        t = index.app.jinja_env.get_template("login.html")
        assert "/logout" in t.render(usuario_logado={"id": "u1"})
        assert "/logout" not in t.render(usuario_logado=None, session={"supabase_token": "velho"})


class ClienteFalso:
    def __init__(self, auth):
        self.auth = auth


def test_pagina_com_sessao_expirada_avisa_e_limpa(monkeypatch):
    monkeypatch.setattr(index, "get_supabase", lambda: ClienteFalso(AuthFalso()))
    cliente = index.app.test_client()
    with cliente.session_transaction() as s:
        s["supabase_token"] = "velho"
    html = cliente.get("/login").get_data(as_text=True)
    assert "Sua sessão expirou" in html
    assert "/logout" not in html
    with cliente.session_transaction() as s:
        assert "supabase_token" not in s
