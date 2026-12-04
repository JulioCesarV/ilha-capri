import os
from urllib.parse import quote
from flask import Flask, render_template, request, redirect, url_for, flash, session, g
from supabase import create_client, ClientOptions
from supabase_auth.errors import AuthApiError, AuthInvalidJwtError, AuthSessionMissingError
from datetime import datetime, date, timezone
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__, template_folder='../templates')

app.secret_key = os.environ.get('FLASK_SECRET_KEY')
if not app.secret_key:
    raise RuntimeError("FLASK_SECRET_KEY não definida. Configure no .env (local) ou nas Environment Variables (Vercel).")

# Cookie de sessão: não enviado em POST vindo de outros sites; só via HTTPS na Vercel
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = bool(os.environ.get('VERCEL'))

SUPABASE_URL = os.environ.get('SUPABASE_URL')
SUPABASE_KEY = os.environ.get('SUPABASE_KEY')

# --- FUSO HORÁRIO ---
# A Vercel roda em UTC; das 21h à meia-noite de Brasília o servidor já
# estaria no dia seguinte. Toda noção de "hoje" usa o horário de Brasília.
FUSO = ZoneInfo('America/Sao_Paulo')

def hoje(agora_utc=None):
    """Data atual em Brasília. `agora_utc` (datetime com fuso) só para testes."""
    agora_utc = agora_utc or datetime.now(timezone.utc)
    return agora_utc.astimezone(FUSO).date()

# --- DATAS E HORÁRIOS PARA A TELA ---
DIAS_SEMANA = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]

def data_por_extenso(d):
    """date(2026, 12, 12) -> "Sábado, 12/12" (sem depender do locale do servidor)."""
    return f"{DIAS_SEMANA[d.weekday()]}, {d.strftime('%d/%m')}"

def _grade(inicio_min, fim_min):
    return [f"{m // 60:02d}:{m % 60:02d}" for m in range(inicio_min, fim_min + 1, 30)]

# Opções do formulário, de meia em meia hora (o servidor aceita qualquer horário válido)
HORARIOS_INICIO = _grade(8 * 60, 21 * 60 + 30)
HORARIOS_FIM = _grade(8 * 60 + 30, 22 * 60)

def usos_anteriores(reservas, hoje_ref):
    """Conta só reservas de dias anteriores a hoje. Retorna (total, data mais recente ou None)."""
    datas = [datetime.strptime(r['reservation_date'], '%Y-%m-%d').date() for r in reservas]
    passadas = [d for d in datas if d < hoje_ref]
    return len(passadas), (max(passadas) if passadas else None)

# --- MINHAS RESERVAS, AVISO NO WHATSAPP E RESUMO DO MÊS ---
MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
         "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]

def separar_reservas(reservas, user):
    """(da unidade do usuário, das outras unidades). Sem login/unidade: tudo em 'outras'."""
    unidade = user.get('unit_number') if user else None
    if not unidade:
        return [], list(reservas)
    minhas = [r for r in reservas if r.get('unit_number') == unidade]
    outras = [r for r in reservas if r.get('unit_number') != unidade]
    return minhas, outras

def texto_aviso_whatsapp(data, inicio, fim, unidade, para_outra_unidade=False):
    quando = f"{data_por_extenso(data)}, das {inicio} às {fim}"
    if para_outra_unidade:  # síndico reservando por um morador
        return f"Reservei a Área Gourmet para a Unidade {unidade}: {quando}."
    return f"Reservei a Área Gourmet: {quando} — Unidade {unidade}."

def link_whatsapp(texto):
    """Sem número: o WhatsApp abre a lista de contatos e a pessoa escolhe para quem mandar."""
    return "https://wa.me/?text=" + quote(texto)

def ler_mes(valor, padrao):
    """"AAAA-MM" -> (ano, mes). Valor ausente ou inválido -> mês de `padrao`."""
    try:
        ano, mes = (int(x) for x in (valor or '').split('-'))
        if 1 <= mes <= 12 and 2000 <= ano <= 2100:
            return ano, mes
    except ValueError:
        pass
    return padrao.year, padrao.month

def mes_vizinho(ano, mes, passo):
    indice = ano * 12 + (mes - 1) + passo
    return f"{indice // 12:04d}-{indice % 12 + 1:02d}"

def nome_mes_vizinho(ano_mes, ano_atual):
    """"2027-01" visto de 2026 -> "Janeiro de 2027"; no mesmo ano, só o mês."""
    ano, mes = int(ano_mes[:4]), int(ano_mes[5:])
    return MESES[mes - 1] if ano == ano_atual else f"{MESES[mes - 1]} de {ano}"

def resumo_mes(reservas, ano, mes):
    prefixo = f"{ano:04d}-{mes:02d}-"
    do_mes = sorted((r for r in reservas if r['reservation_date'].startswith(prefixo)),
                    key=lambda r: (r['reservation_date'], r['start_time']))
    contagem = {}
    for r in do_mes:
        contagem[r['unit_number']] = contagem.get(r['unit_number'], 0) + 1
    por_unidade = sorted(contagem.items(), key=lambda par: (-par[1], par[0]))
    return {"total": len(do_mes), "por_unidade": por_unidade, "lista": do_mes}

# --- HORA E VALIDAÇÃO DE RESERVA ---
def normalizar_hora(texto):
    """Aceita "18", "9", "930", "0930", "9:30", "18:" e devolve "HH:MM".
    Retorna None se não for um horário válido."""
    if texto is None:
        return None
    t = texto.strip()
    if not t.isascii():  # "²" ou "١٨" passam em isdigit() mas não são horas
        return None
    if ':' in t:
        partes = t.split(':')
        if len(partes) != 2:
            return None
        h, m = partes[0], partes[1] or '00'
        if not (h.isdigit() and 1 <= len(h) <= 2 and m.isdigit() and len(m) == 2):
            return None
    elif t.isdigit() and 1 <= len(t) <= 4:
        if len(t) <= 2:
            h, m = t, '00'
        else:
            h, m = t[:-2], t[-2:]
    else:
        return None
    hora, minuto = int(h), int(m)
    if hora > 23 or minuto > 59:
        return None
    return f"{hora:02d}:{minuto:02d}"

HORA_ABERTURA = '08:00'
HORA_FECHAMENTO = '22:00'

def validar_reserva(data_str, inicio_str, fim_str, hoje_ref):
    """Valida data e horários de uma reserva. Retorna (dados, None) com os
    valores normalizados ou (None, mensagem de erro)."""
    try:
        data_obj = datetime.strptime((data_str or '').strip(), '%Y-%m-%d').date()
    except ValueError:
        return None, "⚠️ Erro: Data inválida."

    inicio = normalizar_hora(inicio_str)
    fim = normalizar_hora(fim_str)
    if not inicio or not fim:
        return None, "⚠️ Erro: Horário inválido. Use o formato HH:MM (ex: 18:00)."

    # "HH:MM" com zero à esquerda compara corretamente como texto
    if inicio < HORA_ABERTURA or fim > HORA_FECHAMENTO:
        return None, "⚠️ Erro: Horário permitido apenas das 08:00 às 22:00."

    if data_obj.weekday() == 6:
        return None, "⚠️ Erro: Não são permitidas reservas aos domingos."

    if fim <= inicio:
        return None, "⚠️ Erro: O horário final deve ser depois do horário inicial."

    if data_obj < hoje_ref:
        return None, "⚠️ Erro: Não é possível reservar para datas passadas."

    return {"data": data_obj.isoformat(), "data_obj": data_obj, "inicio": inicio, "fim": fim}, None

# --- UNIDADES ---
UNIDADES = [f"{andar}0{apto}" for andar in range(1, 5) for apto in range(1, 9)]

def unidade_permitida(valor, extras=()):
    """True se o valor é uma das 32 unidades ou um valor legado aceito
    (ex.: a unidade atual de um cadastro antigo)."""
    if not valor:
        return False
    return valor in UNIDADES or valor in [e for e in extras if e]

def unidade_da_reserva(user, unidade_form, unidade_atual=None):
    """Unidade em nome da qual a reserva será feita.
    Morador comum: sempre a do perfil (o formulário é ignorado).
    Admin: a escolhida, se válida (lista, a própria unidade ou a atual da reserva)."""
    if not user.get('is_admin'):
        return user['unit_number']
    if unidade_permitida(unidade_form, extras=(user.get('unit_number'), unidade_atual)):
        return unidade_form
    return None

def mensagem_unidade_invalida(user):
    if not user.get('is_admin') and not user.get('unit_number'):
        return "⚠️ Seu cadastro está sem unidade. Fale com o síndico."
    return "⚠️ Selecione uma unidade válida."

def mensagem_erro_cadastro(erro):
    texto = str(erro).lower()
    if 'already registered' in texto:
        return "⚠️ Este e-mail já está cadastrado. Tente entrar ou fale com o suporte."
    if 'password' in texto:
        return "⚠️ A senha deve ter pelo menos 6 caracteres."
    return "⚠️ Não foi possível criar a conta. Verifique os dados e tente novamente."

# --- CLIENTE SUPABASE ISOLADO POR REQUEST ---
# Não usamos mais um cliente global, pois o SDK do Supabase guarda a sessão
# do último login dentro do cliente, causando vazamento de sessão entre
# requisições de usuários diferentes.
def get_supabase():
    """Cria um cliente Supabase novo por request, autenticado com o JWT
    do usuário logado (se houver). Isso faz o RLS funcionar corretamente."""
    # Sem renovação automática em segundo plano nem sessão guardada no cliente:
    # no servidor cada request cria seu cliente; a renovação é feita em
    # resolver_usuario_auth().
    client = create_client(SUPABASE_URL, SUPABASE_KEY,
                           options=ClientOptions(auto_refresh_token=False, persist_session=False))
    token = session.get('supabase_token')
    if token:
        try:
            client.postgrest.auth(token)
        except Exception:
            # Token inválido/expirado — segue como anon; o carregar_usuario
            # vai retornar None e a rota redireciona pro login.
            pass
    return client

# Erros que significam "login inválido/expirado". Qualquer outro (rede,
# Supabase fora do ar, limite de requisições) NÃO desloga o morador.
ERROS_DE_LOGIN = (AuthApiError, AuthInvalidJwtError, AuthSessionMissingError)

def resolver_usuario_auth(auth, sessao):
    """Descobre o id do usuário pelo token da sessão, renovando o login com o
    refresh_token quando o token de acesso expirou (dura ~1h).
    Retorna (user_id, expirou). Atualiza `sessao` com os tokens novos."""
    token = sessao.get('supabase_token')
    if not token:
        return None, False
    try:
        res = auth.get_user(token)
        if res and res.user:
            return res.user.id, False
    except ERROS_DE_LOGIN:
        pass  # token expirado/inválido: tenta renovar
    except Exception as e:
        app.logger.error(f"Supabase indisponível ao validar login: {e}")
        return None, False
    refresh = sessao.get('refresh_token')
    if refresh:
        try:
            novo = auth.refresh_session(refresh)
            if novo and novo.session and novo.user:
                # o refresh token do Supabase é rotativo: guardar os dois
                sessao['supabase_token'] = novo.session.access_token
                sessao['refresh_token'] = novo.session.refresh_token
                return novo.user.id, False
        except ERROS_DE_LOGIN as e:
            app.logger.info(f"Renovação de sessão recusada: {e}")
        except Exception as e:
            app.logger.error(f"Supabase indisponível ao renovar login: {e}")
            return None, False
    return None, True

@app.before_request
def carregar_usuario():
    g.user = None
    if not session.get('supabase_token'):
        return
    user_id, expirou = resolver_usuario_auth(get_supabase().auth, session)
    if expirou:
        session.clear()
        flash("⚠️ Sua sessão expirou. Entre novamente.")
        return
    if not user_id:
        return
    try:
        # cliente criado depois da renovação, para usar o token novo
        profile = get_supabase().table('profiles').select('*').eq('id', user_id).maybe_single().execute()
        g.user = profile.data if profile else None
    except Exception as e:
        app.logger.error(f"Erro ao carregar perfil: {e}")
        g.user = None

@app.context_processor
def injetar_usuario():
    return {"usuario_logado": g.get('user')}

def verificar_conflito(data, inicio, fim, reserva_id=None):
    db = get_supabase()
    res = db.table('reservations').select('*')\
        .eq('reservation_date', data)\
        .lt('start_time', fim)\
        .gt('end_time', inicio).execute()

    if reserva_id:
        conflitos = [r for r in res.data if str(r['id']) != str(reserva_id)]
        return len(conflitos) > 0
    return len(res.data) > 0

# --- FUNÇÃO AUXILIAR: VALIDAÇÃO DA REGRA DE 15 DIAS ---
def sabado_em_conflito(data_nova, reservas, reserva_id_atual=None):
    """Regra dos 15 dias entre sábados. `reservas` são as reservas da unidade
    (não importa quem criou — a do admin também conta; reserva excluída não
    está mais no banco, então não conta). Retorna a data em conflito
    (dd/mm/aaaa) ou None."""
    for r in reservas:
        if reserva_id_atual and str(r['id']) == str(reserva_id_atual):
            continue
        data_existente = datetime.strptime(r['reservation_date'], '%Y-%m-%d').date()
        if data_existente.weekday() != 5:  # só sábados contam
            continue
        if abs((data_nova - data_existente).days) < 15:
            return data_existente.strftime('%d/%m/%Y')
    return None

def validar_sabado_15_dias(unit_number, data_escolhida_str, reserva_id_atual=None):
    data_nova = datetime.strptime(data_escolhida_str, '%Y-%m-%d').date()
    db = get_supabase()
    res = db.table('reservations').select('id, reservation_date').eq('unit_number', unit_number).execute()
    data_conflito = sabado_em_conflito(data_nova, res.data, reserva_id_atual)
    return data_conflito is None, data_conflito

def marcar_reservas_do_sindico(minhas, user):
    """Marca `feita_pelo_sindico` nas reservas da unidade criadas por um admin,
    para a nota do cartão dizer quem reservou. Se a lista de admins não puder
    ser lida (ex.: RLS), nada é marcado e o cartão usa o texto neutro."""
    de_outros = [r for r in minhas if str(r.get('user_id')) != str(user.get('id'))]
    if not de_outros:
        return
    try:
        res = get_supabase().table('profiles').select('id').eq('is_admin', True).execute()
        admins = {str(p['id']) for p in (res.data or [])}
    except Exception as e:
        app.logger.info(f"Não foi possível listar admins: {e}")
        admins = set()
    for r in de_outros:
        r['feita_pelo_sindico'] = str(r.get('user_id')) in admins

@app.route('/')
def index():
    user = g.user
    hoje_str = hoje().isoformat()

    db = get_supabase()
    res = db.table('reservations').select('*')\
        .gte('reservation_date', hoje_str)\
        .order('reservation_date', desc=False)\
        .order('start_time', desc=False)\
        .execute()

    for r in res.data:
        dt_obj = datetime.strptime(r['reservation_date'], '%Y-%m-%d')
        r['display_date'] = data_por_extenso(dt_obj.date())
        r['display_start'] = r['start_time'][:5]
        r['display_end'] = r['end_time'][:5]

    minhas, outras = separar_reservas(res.data, user)
    marcar_reservas_do_sindico(minhas, user)
    return render_template('index.html', minhas=minhas, outras=outras, user=user,
                           aviso_whatsapp=session.pop('aviso_whatsapp', None))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if password != confirm_password:
            flash("⚠️ As senhas não coincidem. Tente novamente.")
            return redirect(url_for('signup'))

        unidade = request.form.get('unidade')
        if not unidade_permitida(unidade):
            flash("⚠️ Selecione uma unidade válida.")
            return redirect(url_for('signup'))

        try:
            db = get_supabase()
            auth_res = db.auth.sign_up({"email": email, "password": password})
            if auth_res.user:
                db.table('profiles').insert({
                    "id": auth_res.user.id,
                    "email": email,
                    "full_name": f"{request.form.get('nome')} {request.form.get('sobrenome')}",
                    "whatsapp": request.form.get('whatsapp'),
                    "unit_number": unidade,
                    "is_admin": False
                }).execute()
                flash("✅ Conta criada! Faça o login.")
                return redirect(url_for('login'))
        except Exception as e:
            app.logger.error(f"Erro em signup: {e}")
            flash(mensagem_erro_cadastro(e))
            # volta com o formulário preenchido (as senhas nunca são devolvidas)
            return render_template('signup.html', unidades=UNIDADES, form=request.form)
    return render_template('signup.html', unidades=UNIDADES)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            db = get_supabase()
            res = db.auth.sign_in_with_password({
                "email": request.form.get('email'),
                "password": request.form.get('password')
            })
            session['supabase_token'] = res.session.access_token
            session['refresh_token'] = res.session.refresh_token
            return redirect(url_for('index'))
        except Exception as e:
            app.logger.error(f"Erro em login: {e}")
            flash("❌ E-mail ou senha incorretos.")
    return render_template('login.html')

def tela_reserva(user, form=None):
    """Tela de nova reserva. Em caso de erro, `form` traz o que a pessoa já
    tinha escolhido, para ela não precisar preencher tudo de novo."""
    return render_template('reservar.html', user=user, unidades=UNIDADES, form=form,
                           horarios_inicio=HORARIOS_INICIO, horarios_fim=HORARIOS_FIM,
                           hoje_iso=hoje().isoformat())

@app.route('/reservar', methods=['GET', 'POST'])
def reservar():
    user = g.user
    if not user: return redirect(url_for('login'))

    if user.get('is_blocked'):
        flash("⚠️ Sua unidade possui pendências. A reserva não pode ser efetuada. Procure o síndico.")
        return redirect(url_for('index'))

    if request.method == 'POST':
        dados, erro = validar_reserva(request.form.get('data'), request.form.get('inicio'),
                                      request.form.get('fim'), hoje())
        if erro:
            flash(erro)
            return tela_reserva(user, form=request.form)
        data, inicio_str, fim_str = dados['data'], dados['inicio'], dados['fim']

        unidade = unidade_da_reserva(user, request.form.get('unidade'))
        if not unidade:
            flash(mensagem_unidade_invalida(user))
            return tela_reserva(user, form=request.form)

        # REGRA DE 15 DIAS ENTRE SÁBADOS (Admins estão isentos)
        if not user['is_admin'] and dados['data_obj'].weekday() == 5:  # 5 = sábado
            passou_regra, data_conflito = validar_sabado_15_dias(user['unit_number'], data)
            if not passou_regra:
                flash(f"⚠️ Regimento: Sua unidade já tem reserva no sábado {data_conflito}. O intervalo mínimo entre sábados é de 15 dias.")
                return tela_reserva(user, form=request.form)

        if verificar_conflito(data, inicio_str, fim_str):
            flash("⚠️ Erro: Este horário já está ocupado.")
            return tela_reserva(user, form=request.form)

        try:
            db = get_supabase()
            db.table('reservations').insert({
                "user_id": user['id'], "unit_number": unidade,
                "reservation_date": data, "start_time": inicio_str, "end_time": fim_str
            }).execute()
        except Exception as e:
            app.logger.error(f"Erro ao salvar reserva: {e}")
            flash("⚠️ Não foi possível salvar a reserva. Tente novamente ou fale com o síndico.")
            return tela_reserva(user, form=request.form)
        flash("✅ Reserva realizada!")
        # botão "Avisar no WhatsApp" aparece uma vez na página inicial
        session['aviso_whatsapp'] = link_whatsapp(
            texto_aviso_whatsapp(dados['data_obj'], inicio_str, fim_str, unidade,
                                 para_outra_unidade=unidade != user.get('unit_number')))
        return redirect(url_for('index'))
    return tela_reserva(user)

def tela_edicao(user, reserva, form=None):
    """Tela de edição. Em caso de erro, `form` traz o que a pessoa tinha escolhido."""
    return render_template('editar.html', r=reserva, user=user, unidades=UNIDADES, form=form,
                           horarios_inicio=HORARIOS_INICIO, horarios_fim=HORARIOS_FIM,
                           hoje_iso=hoje().isoformat())

@app.route('/editar/<id>', methods=['GET', 'POST'])
def editar(id):
    user = g.user
    db = get_supabase()

    try:
        res_data_obj = db.table('reservations').select('*').eq('id', id).maybe_single().execute()
    except Exception:
        res_data_obj = None

    if not user or not res_data_obj or not res_data_obj.data:
        return redirect(url_for('index'))

    res_data = res_data_obj.data

    if not (user['is_admin'] or str(user['id']) == str(res_data['user_id'])):
        flash("⚠️ Sem permissão para editar.")
        return redirect(url_for('index'))

    if user.get('is_blocked'):
        flash("⚠️ Sua unidade possui pendências. Não é possível editar reservas. Procure o síndico.")
        return redirect(url_for('index'))

    if request.method == 'POST':
        dados, erro = validar_reserva(request.form.get('data'), request.form.get('inicio'),
                                      request.form.get('fim'), hoje())
        if erro:
            flash(erro)
            return tela_edicao(user, res_data, form=request.form)
        data, inicio_str, fim_str = dados['data'], dados['inicio'], dados['fim']

        unidade = unidade_da_reserva(user, request.form.get('unidade'), unidade_atual=res_data['unit_number'])
        if not unidade:
            flash(mensagem_unidade_invalida(user))
            return tela_edicao(user, res_data, form=request.form)

        # REGRA DE 15 DIAS ENTRE SÁBADOS NA EDIÇÃO (Admins estão isentos)
        if not user['is_admin'] and dados['data_obj'].weekday() == 5:  # 5 = sábado
            passou_regra, data_conflito = validar_sabado_15_dias(user['unit_number'], data, id)
            if not passou_regra:
                flash(f"⚠️ Regimento: Sua unidade já tem reserva no sábado {data_conflito}. O intervalo mínimo entre sábados é de 15 dias.")
                return tela_edicao(user, res_data, form=request.form)

        if verificar_conflito(data, inicio_str, fim_str, id):
            flash("⚠️ Erro: Conflito de horário.")
            return tela_edicao(user, res_data, form=request.form)

        alteracoes = {"reservation_date": data, "start_time": inicio_str, "end_time": fim_str}
        if user['is_admin']:
            alteracoes["unit_number"] = unidade
        try:
            db.table('reservations').update(alteracoes).eq('id', id).execute()
        except Exception as e:
            app.logger.error(f"Erro ao atualizar reserva: {e}")
            flash("⚠️ Não foi possível salvar a reserva. Tente novamente ou fale com o síndico.")
            return tela_edicao(user, res_data, form=request.form)
        flash("✅ Atualizado com sucesso!")
        return redirect(url_for('index'))
    return tela_edicao(user, res_data)

@app.route('/delete/<id>', methods=['POST'])
def delete(id):
    user = g.user
    if not user:
        return redirect(url_for('login'))

    db = get_supabase()
    try:
        res = db.table('reservations').select('id, unit_number, user_id')\
            .eq('id', id).maybe_single().execute()
    except Exception:
        res = None

    if not res or not res.data:
        flash("⚠️ Reserva não encontrada.")
        return redirect(url_for('index'))

    res = res.data

    if not (user['is_admin'] or str(user['id']) == str(res['user_id'])):
        flash("⚠️ Você não tem permissão para excluir esta reserva.")
        return redirect(url_for('index'))

    try:
        db.table('reservations').delete().eq('id', id).execute()
    except Exception as e:
        app.logger.error(f"Erro ao cancelar reserva: {e}")
        flash("⚠️ Não foi possível cancelar a reserva. Tente novamente.")
        return redirect(url_for('index'))
    flash("✅ Reserva cancelada.")
    return redirect(url_for('index'))

@app.route('/admin/usuarios')
def admin_usuarios():
    user = g.user
    if not user or not user['is_admin']:
        return redirect(url_for('index'))

    db = get_supabase()
    profiles_res = db.table('profiles').select('*').order('unit_number').execute()
    profiles = profiles_res.data
    reservations_res = db.table('reservations').select('*').execute()
    all_reservations = reservations_res.data
    data_hoje = hoje()

    for p in profiles:
        # Por unidade: inclui reservas que o admin fez para a unidade
        da_unidade = [r for r in all_reservations if p.get('unit_number') and r['unit_number'] == p['unit_number']]
        total, ultima = usos_anteriores(da_unidade, data_hoje)
        p['total_uses'] = total
        p['last_use'] = data_por_extenso(ultima) if ultima else "Nenhuma"

        raw_phone = ''.join(filter(str.isdigit, p['whatsapp'] or ''))
        if not raw_phone:
            p['wa_link'] = None
        else:
            if not raw_phone.startswith('55'):
                raw_phone = '55' + raw_phone
            p['wa_link'] = f"https://wa.me/{raw_phone}"

    return render_template('usuarios.html', profiles=profiles, user=user)

@app.route('/admin/resumo')
def admin_resumo():
    user = g.user
    if not user or not user['is_admin']:
        return redirect(url_for('index'))

    ano, mes = ler_mes(request.args.get('mes'), hoje())
    anterior, proximo = mes_vizinho(ano, mes, -1), mes_vizinho(ano, mes, 1)
    try:
        res = get_supabase().table('reservations').select('*')\
            .gte('reservation_date', f"{ano:04d}-{mes:02d}-01")\
            .lt('reservation_date', f"{proximo}-01").execute()
        reservas = res.data or []
    except Exception as e:
        app.logger.error(f"Erro ao carregar resumo do mês: {e}")
        flash("⚠️ Não foi possível carregar as reservas. Tente novamente.")
        reservas = []

    resumo = resumo_mes(reservas, ano, mes)
    for r in resumo['lista']:
        r['display_date'] = data_por_extenso(datetime.strptime(r['reservation_date'], '%Y-%m-%d').date())
        r['display_start'] = r['start_time'][:5]
        r['display_end'] = r['end_time'][:5]

    return render_template('resumo.html', user=user, resumo=resumo,
                           titulo=f"{MESES[mes - 1]} de {ano}",
                           anterior=anterior, proximo=proximo,
                           titulo_anterior=nome_mes_vizinho(anterior, ano),
                           titulo_proximo=nome_mes_vizinho(proximo, ano))

@app.route('/admin/usuario/toggle_block/<id>', methods=['POST'])
def toggle_block(id):
    user = g.user
    if not user or not user['is_admin']: return redirect(url_for('index'))
    db = get_supabase()
    try:
        target = db.table('profiles').select('is_blocked').eq('id', id).maybe_single().execute()
    except Exception:
        target = None
    if not target or not target.data:
        flash("⚠️ Morador não encontrado.")
        return redirect(url_for('admin_usuarios'))
    novo_status = not target.data['is_blocked']
    db.table('profiles').update({"is_blocked": novo_status}).eq('id', id).execute()
    return redirect(url_for('admin_usuarios'))

@app.route('/admin/usuario/editar/<id>', methods=['GET', 'POST'])
def admin_editar_usuario(id):
    user = g.user
    if not user or not user['is_admin']: return redirect(url_for('index'))
    db = get_supabase()
    if request.method == 'POST':
        # Não permite um admin se rebaixar
        if str(id) == str(user['id']) and request.form.get('is_admin') != '1':
            flash("⚠️ Você não pode remover seu próprio acesso de administrador.")
            return redirect(url_for('admin_editar_usuario', id=id))
        try:
            atual = db.table('profiles').select('unit_number').eq('id', id).maybe_single().execute()
        except Exception:
            atual = None
        if not atual or not atual.data:
            flash("⚠️ Morador não encontrado.")
            return redirect(url_for('admin_usuarios'))
        unidade_atual = atual.data['unit_number']
        unidade = request.form.get('unidade')
        if not unidade_permitida(unidade, extras=(unidade_atual,)):
            flash("⚠️ Selecione uma unidade válida.")
            return redirect(url_for('admin_editar_usuario', id=id))
        db.table('profiles').update({
            "full_name": request.form.get('nome'),
            "email": request.form.get('email'),
            "whatsapp": request.form.get('whatsapp'),
            "unit_number": unidade,
            "is_admin": request.form.get('is_admin') == '1'
        }).eq('id', id).execute()
        flash("✅ Morador atualizado!")
        return redirect(url_for('admin_usuarios'))
    try:
        target = db.table('profiles').select('*').eq('id', id).maybe_single().execute()
    except Exception:
        target = None
    if not target or not target.data:
        flash("⚠️ Morador não encontrado.")
        return redirect(url_for('admin_usuarios'))
    return render_template('admin_edit_user.html', u=target.data, current_user=user, unidades=UNIDADES)

@app.route('/logout')
def logout():
    # Encerra o login também no Supabase (invalida o refresh token)
    token = session.get('supabase_token')
    if token:
        try:
            get_supabase().auth.admin.sign_out(token, 'local')
        except Exception as e:
            app.logger.info(f"Falha ao encerrar sessão no Supabase: {e}")
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)