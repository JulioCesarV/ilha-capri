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
