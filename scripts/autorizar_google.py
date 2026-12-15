"""Gera o GOOGLE_REFRESH_TOKEN da sua conta Google (rode uma vez, na sua máquina).

    python scripts/autorizar_google.py caminho/para/client_secret.json

Abre o navegador, você autoriza Sheets e Drive, e o script imprime os três valores
para cadastrar como secrets no GitHub.
"""
import json
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

ESCOPOS = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]

if len(sys.argv) != 2:
    sys.exit(__doc__)

arquivo = sys.argv[1]
fluxo = InstalledAppFlow.from_client_secrets_file(arquivo, ESCOPOS)
cred = fluxo.run_local_server(port=0, access_type="offline", prompt="consent")
cliente = json.load(open(arquivo))
cliente = cliente.get("installed") or cliente.get("web")

print("\nCadastre estes secrets no repositório (Settings > Secrets and variables > Actions):\n")
print(f"GOOGLE_CLIENT_ID={cliente['client_id']}")
print(f"GOOGLE_CLIENT_SECRET={cliente['client_secret']}")
print(f"GOOGLE_REFRESH_TOKEN={cred.refresh_token}")
