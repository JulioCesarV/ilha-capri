import index
from supabase_auth.errors import AuthApiError, AuthRetryableError


class U:  # imita a resposta do supabase
    def __init__(self, **kw):
        self.__dict__.update(kw)


class AuthFalso:
    def __init__(self, validos=(), refresh_ok=None):
        self.validos, self.refresh_ok = set(validos), refresh_ok

    def get_user(self, jwt):
        if jwt in self.validos:
            return U(user=U(id="u1"))
        raise AuthApiError("JWT expired", 401, None)

    def refresh_session(self, rt):
        if rt == self.refresh_ok:
            return U(session=U(access_token="novo", refresh_token="rt2"), user=U(id="u1"))
        raise AuthApiError("Invalid Refresh Token", 400, None)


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


class AuthForaDoAr:
    def get_user(self, jwt):
        raise AuthRetryableError("Service Unavailable", 503)

    def refresh_session(self, rt):
        raise ConnectionError("rede caiu")


def test_supabase_fora_do_ar_nao_desloga():
    s = {"supabase_token": "t", "refresh_token": "rt1"}
    assert index.resolver_usuario_auth(AuthForaDoAr(), s) == (None, False)
    assert s == {"supabase_token": "t", "refresh_token": "rt1"}


def test_refresh_com_erro_de_rede_nao_desloga():
    class Auth(AuthFalso):
        def refresh_session(self, rt):
            raise ConnectionError("rede caiu")
    s = {"supabase_token": "velho", "refresh_token": "rt1"}
    assert index.resolver_usuario_auth(Auth(), s) == (None, False)
    assert s["refresh_token"] == "rt1"


class AdminAuth:
    def __init__(self):
        self.encerradas = []

    def sign_out(self, jwt, scope="global"):
        self.encerradas.append((jwt, scope))


class AuthComAdmin(AuthFalso):
    def __init__(self):
        super().__init__(validos={"t"})
        self.admin = AdminAuth()


def test_sair_encerra_a_sessao_no_supabase(monkeypatch):
    auth = AuthComAdmin()
    monkeypatch.setattr(index, "get_supabase", lambda: ClienteFalso(auth))
    monkeypatch.setitem(index.app.before_request_funcs, None, [])
    cliente = index.app.test_client()
    with cliente.session_transaction() as s:
        s["supabase_token"] = "t"
        s["refresh_token"] = "rt1"
    cliente.get("/logout")
    assert auth.admin.encerradas == [("t", "local")]
    with cliente.session_transaction() as s:
        assert "refresh_token" not in s


def test_cookie_de_sessao_samesite_lax():
    assert index.app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
