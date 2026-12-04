import os
import sys

# Credenciais FALSAS: os testes nunca acessam o Supabase real.
# load_dotenv() não sobrescreve variáveis já definidas.
os.environ["FLASK_SECRET_KEY"] = "teste"
os.environ["SUPABASE_URL"] = "http://localhost.invalid"
os.environ["SUPABASE_KEY"] = "chave-falsa"

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "api"))
