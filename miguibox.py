# miguibox.py
import os
import streamlit as st
import requests
import pandas as pd
from urllib.parse import urlencode

# pegar credenciais do ambiente (não coloque em código)
CLIENT_ID = os.environ.get("ML_CLIENT_ID")
CLIENT_SECRET = os.environ.get("ML_CLIENT_SECRET")
REDIRECT_URI = os.environ.get("ML_REDIRECT_URI")  # ex: https://miguibox.onrender.com

st.set_page_config(page_title="Miguibox", page_icon="📦", layout="wide")
st.title("📦 Miguibox — Anúncios Mercado Livre")

if not (CLIENT_ID and CLIENT_SECRET and REDIRECT_URI):
    st.warning("Configurar variáveis de ambiente: ML_CLIENT_ID, ML_CLIENT_SECRET e ML_REDIRECT_URI.\n\nNo Render: Settings → Environment → Environment Variables.")
    st.stop()

def build_auth_url():
    params = {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
    }
    return "https://auth.mercadolivre.com.br/authorization?" + urlencode(params)

if "access_token" not in st.session_state:
    st.session_state.access_token = None

st.markdown("### 1) Login seguro")
col1, col2 = st.columns([1,3])
with col1:
    if st.button("🔐 Login Mercado Livre"):
        st.markdown(f"[Abrir Mercado Livre para autorizar]({build_auth_url()})")
        st.info("Ao concluir, você será redirecionado de volta para este app com o parâmetro `code` na URL.")
with col2:
    st.write("Use o botão acima para iniciar o OAuth. Não armazenamos usuário/senha.")

# Captura código de autorização (Streamlit adiciona query params)
params = st.experimental_get_query_params()
if "code" in params and not st.session_state.access_token:
    auth_code = params["code"][0]
    st.info("Trocando código por token...")
    token_url = "https://api.mercadolibre.com/oauth/token"
    payload = {
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code": auth_code,
        "redirect_uri": REDIRECT_URI
    }
    headers = {"accept": "application/json", "content-type": "application/x-www-form-urlencoded"}
    r = requests.post(token_url, data=payload, headers=headers)
    token_data = r.json()
    if r.ok and "access_token" in token_data:
        st.session_state.access_token = token_data["access_token"]
        st.success("✅ Autenticado com sucesso!")
    else:
        st.error(f"Erro ao autenticar: {token_data}")

def fetch_all_items(access_token):
    headers = {"Authorization": f"Bearer {access_token}"}
    me = requests.get("https://api.mercadolibre.com/users/me", headers=headers).json()
    user_id = me.get("id")
    if not user_id:
        raise Exception("Não foi possível obter user_id do Mercado Livre.")

    items = []
    limit = 50
    offset = 0
    while True:
        resp = requests.get(f"https://api.mercadolibre.com/users/{user_id}/items/search",
                            headers=headers, params={"limit": limit, "offset": offset})
        data = resp.json()
        results = data.get("results", [])
        if not results:
            break
        items.extend(results)
        offset += len(results)
        if len(results) < limit:
            break

    anuncios = []
    for item_id in items:
        d = requests.get(f"https://api.mercadolibre.com/items/{item_id}", headers=headers).json()
        anuncios.append({
            "item_id": item_id,
            "SKU": d.get("seller_custom_field", ""),
            "Título": d.get("title", ""),
            "Preço": d.get("price"),
            "Estoque": d.get("available_quantity"),
            "Status": d.get("status"),
            "Link": d.get("permalink", "")
        })

    df = pd.DataFrame(anuncios)
    return df

if st.session_state.access_token:
    st.markdown("### 2) Anúncios")
    if st.button("🔄 Atualizar anúncios"):
        with st.spinner("Buscando anúncios no Mercado Livre..."):
            try:
                df = fetch_all_items(st.session_state.access_token)
                st.session_state.df_anuncios = df
                st.success(f"{len(df)} anúncios carregados.")
            except Exception as e:
                st.error(f"Erro: {e}")

    if "df_anuncios" in st.session_state:
        df = st.session_state.df_anuncios
        st.dataframe(df)
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("📥 Exportar CSV", csv, "anuncios_ml.csv", mime="text/csv")
