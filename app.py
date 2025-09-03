# Salve este código em um arquivo chamado, por exemplo, app.py
import streamlit as st
import pandas as pd
import csv
from datetime import datetime
import os
import requests
import time
import re
import io # Import the io module

# --- Dicionários de Mapeamento ---
MAPA_CONDICAO = {
    'M': 'Near Mint', 'NM': 'Near Mint', 'SP': 'Lightly Played',
    'MP': 'Moderately Played', 'HP': 'Heavily Played', 'D': 'Damaged'
}
MAPA_IDIOMA = {
    'BR': 'Portuguese', 'PT': 'Portuguese', 'EN': 'English', 'DE': 'German',
    'ES': 'Spanish', 'FR': 'French', 'IT': 'Italian', 'JP': 'Japanese',
    'KO': 'Korean', 'RU': 'Russian', 'TW': 'Chinese Traditional'
}

# --- Funções de Transformação ---
def determinar_foil(extras_str):
    extras_lower = extras_str.lower()
    if 'foil etched' in extras_lower or 'foil especial' in extras_lower:
        return 'etched'
    if 'foil' in extras_lower:
        return 'foil'
    return ''

def search_scryfall_sync(name):
    base_url = "https://api.scryfall.com/cards/"
    if not name:
        return None
    try:
        # Add a small delay before making the request
        time.sleep(0.05)
        response = requests.get(f"{base_url}search", params={'q': f'!"{name}"'})
        response.raise_for_status()
        search_result = response.json()

        if search_result['total_cards'] >= 1:
            return search_result['data'][0]
        else:
            return None
    except requests.exceptions.RequestException as e:
        st.warning(f"Erro ao buscar '{name}' no Scryfall: {e}. Pulando.")
        return None

# --- Lógica Principal do Script (Adaptada para Streamlit) ---
def converter_csv(uploaded_file):
    """
    Reads the uploaded CSV file, converts row by row to Moxfield format
    and returns the output as bytes.
    Includes error handling for Scryfall lookup failures.
    """
    try:
        # Use StringIO to read the uploaded file with latin-1 encoding
        stringio = io.StringIO(uploaded_file.getvalue().decode('latin-1'))

        # Count total lines for progress
        stringio.seek(0) # Go to the start of the file
        total_lines = sum(1 for line in stringio) - 1 # Subtract 1 for header
        stringio.seek(0) # Go back to the start

        leitor_csv = csv.DictReader(stringio)

        # Prepare output in a StringIO buffer
        output_stringio = io.StringIO()
        cabecalhos_saida = [
            'Count', 'Tradelist Count', 'Name', 'Edition', 'Condition',
            'Language', 'Foil', 'Tags', 'Last Modified', 'Collector Number',
            'Alter', 'Proxy', 'Purchase Price'
        ]
        escritor_csv = csv.DictWriter(output_stringio, fieldnames=cabecalhos_saida)
        escritor_csv.writeheader()

        total_linhas_processadas = 0
        # Use a Streamlit empty container to update the status message
        status_text = st.empty()

        for linha in leitor_csv:
            total_linhas_processadas += 1
            # Update progress
            percentage_complete = int((total_linhas_processadas / total_lines) * 100)
            status_text.info(f"Processando... {total_linhas_processadas}/{total_lines} cards ({percentage_complete}%)")


            try:
                original_name = linha.get('Card (EN)', '')
                cleaned_name = original_name

                # Remove text within parentheses (e.g., "(Display Commander)", "(#252)")
                cleaned_name = re.sub(r'\(.*?\)', '', cleaned_name).strip()
                # For double-faced cards with "//", use only the first part
                if '//' in cleaned_name:
                    cleaned_name = cleaned_name.split('//')[0].strip()

                scryfall_card_info = search_scryfall_sync(cleaned_name)

                timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')

                linha_convertida = {
                    'Count': linha.get('Quantidade', '0'),
                    'Tradelist Count': linha.get('Quantidade', '0'),
                    'Name': original_name, # Start with original name, update if Scryfall finds a match
                    'Edition': scryfall_card_info.get('set', '').upper() if scryfall_card_info else '',
                    'Condition': MAPA_CONDICAO.get(linha.get('Qualidade (M NM SP MP HP D)', ''), 'Near Mint'),
                    'Language': MAPA_IDIOMA.get(linha.get('Idioma (BR EN DE ES FR IT JP KO RU TW)', ''), 'English'),
                    'Foil': '', # Set Foil to empty string for non-foil
                    'Tags': '',
                    'Last Modified': timestamp,
                    'Collector Number': scryfall_card_info.get('collector_number', linha.get('Card #', '')) if scryfall_card_info else linha.get('Card #', ''),
                    'Alter': 'False',
                    'Proxy': 'False',
                    'Purchase Price': '0.00'
                }

                if scryfall_card_info:
                    linha_convertida['Name'] = scryfall_card_info.get('name', original_name)
                    # Foil status from Scryfall is ignored as per user request
                    # linha_convertida['Foil'] = 'foil' if scryfall_card_info.get('foil', False) else determinar_foil(linha.get('Extras', ''))
                else:
                    original_set = linha.get('Edicao (Sigla)', '')
                    original_collector_number = linha.get('Card #', '')
                    linha_convertida['Tags'] = f"Review: Scryfall Match Failed - Original Name: {original_name}, Set: {original_set}, #: {original_collector_number}"


                escritor_csv.writerow(linha_convertida)


            except Exception as e:
                 st.error(f"Erro ao processar a linha {total_linhas_processadas}: {linha}. Detalhe: {e}")

        # Update status to complete after the loop
        status_text.info("Processamento concluído. Gerando arquivo...")

        return output_stringio.getvalue().encode('utf-8') # Return as bytes for download

    except Exception as e:
        st.error(f"Ocorreu um erro durante a conversão: {e}")
        return None

# --- Streamlit App ---
st.title("Conversor Ligamagic para Moxfield")

st.write("Faça upload do seu arquivo CSV exportado do Ligamagic para convertê-lo para o formato de importação do Moxfield.")

# Add the informative message here
st.markdown("""
**Informações Importantes:**
*   Este conversor foca em manter o **Nome** e a **Quantidade** dos seus cards para facilitar a montagem de decks no Moxfield.
*   As informações de **Edição** e se o card é **Foil** serão padronizadas ou perdidas no arquivo de saída.
*   Coleções muito grandes podem levar alguns minutos para serem processadas devido às buscas no banco de dados do Scryfall.
*   Cards que não puderam ser totalmente identificados no Scryfall estarão marcados com a tag "Review: Scryfall Match Failed" na coluna 'Tags' e podem precisar de ajuste manual no Moxfield.
""")


uploaded_file = st.file_uploader("Escolha um arquivo CSV", type="csv")

if uploaded_file is not None:
    st.info("Arquivo carregado com sucesso. Processando...")

    # Perform conversion
    output_csv_bytes = converter_csv(uploaded_file)

    if output_csv_bytes:
        st.success("Conversão concluída!")
        st.download_button(
            label="Baixar arquivo Moxfield CSV",
            data=output_csv_bytes,
            file_name="moxfield_import.csv",
            mime="text/csv"
        )
        # The informative message was moved, so remove it from here
        # st.markdown("""
        # **Informações Importantes:**
        # *   Este conversor foca em manter o **Nome** e a **Quantidade** dos seus cards para facilitar a montagem de decks no Moxfield.
        # *   As informações de **Edição** e se o card é **Foil** serão padronizadas ou perdidas no arquivo de saída.
        # *   Coleções muito grandes podem levar algum tempo para serem processadas devido às buscas no banco de dados do Scryfall.
        # *   Cards que não puderam ser totalmente identificados no Scryfall estarão marcados com a tag "Review: Scryfall Match Failed" na coluna 'Tags' e podem precisar de ajuste manual no Moxfield.
        # """)
