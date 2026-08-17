import logging
import os
import re
from urllib.parse import quote

import requests
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Olá! 🤖\n\n"
        "Envie-me um **CEP** para buscar o endereço.\n\n"
        "💡 **Dica:** Você também pode digitar o CEP seguido do número do imóvel!\n"
        "Exemplos:\n"
        "• `01001-000`\n"
        "• `01001-000, 500`\n"
        "• `01001000 500`",
        parse_mode="Markdown"
    )

async def buscar_cep(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text.strip()
    
    # Extrai o primeiro grupo de 8 dígitos como sendo o CEP
    match_cep = re.search(r'\b\d{5}[-.\s]?\d{3}\b', texto)
    
    if not match_cep:
        await update.message.reply_text("❌ Não encontrei um CEP válido! Envie no formato `01001-000` ou `01001000, 123`.", parse_mode="Markdown")
        return
        
    cep_bruto = match_cep.group(0)
    cep = re.sub(r'\D', '', cep_bruto) # Apenas os dígitos do CEP
    
    # O que sobrou da mensagem após remover o CEP pode conter o número
    resto_texto = texto.replace(cep_bruto, '').strip(' ,.-')
    
    # Tenta extrair apenas os números restantes para o número da residência/imóvel
    match_numero = re.search(r'\d+', resto_texto)
    numero = match_numero.group(0) if match_numero else None
    
    # Endpoint da API ViaCEP
    url = f"https://viacep.com.br/ws/{cep}/json/"
    
    try:
        response = requests.get(url, timeout=5)  # noqa: ASYNC210
        data = response.json()
        
        if "erro" in data and data["erro"] is True:
            await update.message.reply_text("⚠️ CEP não encontrado na base de dados.")
            return
            
        logradouro = data.get('logradouro') or ''
        bairro = data.get('bairro') or ''
        localidade = data.get('localidade') or ''
        uf = data.get('uf') or ''
        
        # Constrói o texto do logradouro incluindo o número (se foi digitado)
        logradouro_completo = f"{logradouro}, {numero}" if (logradouro and numero) else logradouro
        
        # Termo completo de busca enviado ao Maps/Waze
        termo_busca = f"{logradouro_completo}, {bairro}, {localidade} - {uf}, {cep}".strip(", ")
        endereco_encoded = quote(termo_busca)
        
        link_maps = f"https://www.google.com/maps/search/?api=1&query={endereco_encoded}"
        link_waze = f"https://waze.com/ul?q={endereco_encoded}&navigate=yes"
        
        # Monta a resposta exibida no Telegram
        resposta = (
            f"📍 **Endereço Encontrado:**\n\n"
            f"• **Logradouro:** {logradouro if logradouro else 'Não informado'}\n"
            f"• **Número:** {numero if numero else 'Não informado'}\n"
            f"• **Bairro:** {bairro if bairro else 'Não informado'}\n"
            f"• **Cidade/UF:** {localidade} - {uf}\n"
            f"• **CEP:** {data.get('cep', cep)}\n\n"
            f"🗺️ **Abrir no GPS:**\n"
            f"• [Abrir no Google Maps]({link_maps})\n"
            f"• [Abrir no Waze]({link_waze})"
        )
        
        await update.message.reply_text(
            resposta, 
            parse_mode="Markdown", 
            disable_web_page_preview=True
        )
        
    except Exception as e:  # noqa: BLE001
        logging.error(f"Erro na consulta: {e}")  # noqa: LOG015
        await update.message.reply_text("💥 Ocorreu um erro ao consultar o CEP. Tente novamente mais tarde.")

if __name__ == '__main__':
    # Busca o token nas variáveis do servidor. Se não achar, usa o valor padrão.
    TOKEN = os.environ.get('TELEGRAM_TOKEN', 'SEU_TOKEN_AQUI_PARA_TESTE_LOCAL')
    
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, buscar_cep))
    
    print("🤖 Bot iniciado com sucesso!")
    app.run_polling()