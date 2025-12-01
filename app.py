import sqlite3
import uuid
import random
from flask import Flask, request, render_template_string, redirect, url_for

app = Flask(__name__)
DB_NAME = "amigo_secreto.db"

# --- CONFIGURAÇÃO DO BANCO DE DADOS (SQLite) ---
def init_db():
    """Inicializa o banco de dados se não existir."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    # Tabela simples para guardar tudo
    c.execute('''CREATE TABLE IF NOT EXISTS participantes
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  nome TEXT NOT NULL,
                  telefone TEXT NOT NULL,
                  amigo_id INTEGER,
                  link_hash TEXT UNIQUE)''')
    conn.commit()
    conn.close()

# Inicializa o banco ao iniciar o app
init_db()

# --- TEMPLATES HTML (Embutidos para facilitar o uso em arquivo único) ---

# CSS Básico para ficar bonito no celular
CSS = """
<style>
    body { font-family: sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; background: #f4f4f9; }
    .card { background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); }
    input, button { width: 100%; padding: 10px; margin: 5px 0; border-radius: 5px; border: 1px solid #ddd; }
    button { background: #28a745; color: white; border: none; cursor: pointer; font-weight: bold; }
    button.secondary { background: #007bff; }
    button.danger { background: #dc3545; }
    .list-item { padding: 10px; border-bottom: 1px solid #eee; display: flex; justify-content: space-between; align-items: center; }
    .reveal-box { text-align: center; padding: 40px; font-size: 1.5em; background: #fff3cd; border: 2px dashed #ffecb5; margin-top: 20px; display: none; }
    h1, h2 { text-align: center; color: #333; }
    .whatsapp-btn { display: inline-block; text-decoration: none; background: #25D366; color: white; padding: 5px 10px; border-radius: 5px; font-size: 0.8em; }
</style>
"""

TEMPLATE_ADMIN = """
<!DOCTYPE html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1">""" + CSS + """</head>
<body>
    <h1>🎅 Gerenciador Amigo Secreto</h1>
    
    <!-- Formulário de Cadastro -->
    <div class="card">
        <h3>1. Adicionar Participante</h3>
        <form action="/adicionar" method="POST">
            <input type="text" name="nome" placeholder="Nome (ex: João)" required>
            <input type="tel" name="telefone" placeholder="Whatsapp (ex: 11999998888)" required>
            <button type="submit">Adicionar Pessoa</button>
        </form>
    </div>
    <br>

    <!-- Lista e Sorteio -->
    <div class="card">
        <h3>2. Participantes ({% raw %}{{ total }}{% endraw %})</h3>
        {% raw %}{% for p in participantes %}{% endraw %}
        <div class="list-item">
            <span>{% raw %}{{ p[1] }}{% endraw %} <small>({% raw %}{{ p[2] }}{% endraw %})</small></span>
            <a href="/deletar/{% raw %}{{ p[0] }}{% endraw %}" style="color:red; text-decoration:none;">X</a>
        </div>
        {% raw %}{% endfor %}{% endraw %}
        
        <br>
        {% raw %}{% if total > 1 %}{% endraw %}
        <form action="/realizar_sorteio" method="POST">
            <button type="submit" class="secondary" onclick="return confirm('Isso vai apagar o sorteio anterior. Continuar?')">🎲 REALIZAR SORTEIO</button>
        </form>
        {% raw %}{% endif %}{% endraw %}
    </div>
    <br>

    <!-- Área de Envio (Só aparece após sorteio) -->
    {% raw %}{% if sorteio_feito %}{% endraw %}
    <div class="card" style="border: 2px solid #28a745;">
        <h3>3. Enviar Links (Admin)</h3>
        <p>Clique no botão verde para abrir o WhatsApp da pessoa com o link pronto.</p>
        {% raw %}{% for p in participantes %}{% endraw %}
        <div class="list-item">
            <b>{% raw %}{{ p[1] }}{% endraw %}</b>
            <!-- Gera link do WhatsApp API -->
            <a href="https://wa.me/55{% raw %}{{ p[2] }}{% endraw %}?text=Olá {% raw %}{{ p[1] }}{% endraw %}! Seu amigo secreto foi sorteado. Veja quem você tirou aqui: {% raw %}{{ host_url }}/revelar/{{ p[4] }}{% endraw %}" target="_blank" class="whatsapp-btn">
                Enviar WhatsApp 📤
            </a>
        </div>
        {% raw %}{% endfor %}{% endraw %}
        <br>
        <form action="/resetar" method="POST">
            <button class="danger" onclick="return confirm('Apagar tudo?')">Resetar Tudo</button>
        </form>
    </div>
    {% raw %}{% endif %}{% endraw %}
</body>
</html>
"""

TEMPLATE_REVELAR = """
<!DOCTYPE html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1">""" + CSS + """</head>
<body>
    <div class="card" style="margin-top: 50px;">
        <h1>🎄 Olá, {% raw %}{{ meu_nome }}{% endraw %}!</h1>
        <p style="text-align:center;">Você está participando do Amigo Secreto.</p>
        
        <button onclick="document.getElementById('segredo').style.display = 'block'; this.style.display = 'none';" style="padding: 20px; font-size: 1.2em;">
            👁️ VER QUEM EU TIREI
        </button>

        <div id="segredo" class="reveal-box">
            Você tirou:<br>
            <strong style="font-size: 1.5em; color: #d63384;">{% raw %}{{ amigo_nome }}{% endraw %}</strong>
        </div>
        
        <p style="text-align:center; margin-top:20px; color:#777; font-size:0.8em;">Tire um print para não esquecer!<br>🤫 É segredo!</p>
    </div>
</body>
</html>
"""

# --- ROTAS DO FLASK ---

@app.route('/')
def admin():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM participantes")
    participantes = c.fetchall()
    
    # Verifica se o sorteio já foi feito (se alguém tem amigo_id definido)
    c.execute("SELECT COUNT(*) FROM participantes WHERE amigo_id IS NOT NULL")
    sorteio_feito = c.fetchone()[0] > 0
    conn.close()
    
    # Pega a URL base do site atual para gerar os links
    host_url = request.url_root.strip('/')
    
    return render_template_string(TEMPLATE_ADMIN, participantes=participantes, total=len(participantes), sorteio_feito=sorteio_feito, host_url=host_url)

@app.route('/adicionar', methods=['POST'])
def adicionar():
    nome = request.form.get('nome')
    # Limpa o telefone para manter apenas números
    telefone = ''.join(filter(str.isdigit, request.form.get('telefone')))
    
    # Gera um hash único para o link dessa pessoa
    link_hash = str(uuid.uuid4())[:8]

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("INSERT INTO participantes (nome, telefone, link_hash) VALUES (?, ?, ?)", (nome, telefone, link_hash))
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))

@app.route('/deletar/<int:id>')
def deletar(id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM participantes WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))

@app.route('/realizar_sorteio', methods=['POST'])
def realizar_sorteio():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT id, nome FROM participantes")
    pessoas = c.fetchall() # Lista de tuplas (id, nome)
    
    if len(pessoas) < 2:
        return "Precisa de pelo menos 2 pessoas!", 400

    # Algoritmo de Sorteio Circular (Garante que ninguém se tira)
    random.shuffle(pessoas)
    
    for i in range(len(pessoas)):
        doador = pessoas[i]
        # O receptor é o próximo da lista (o último pega o primeiro)
        receptor = pessoas[(i + 1) % len(pessoas)]
        
        # Atualiza no banco quem o doador tirou
        c.execute("UPDATE participantes SET amigo_id = ? WHERE id = ?", (receptor[0], doador[0]))
    
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))

@app.route('/revelar/<link_hash>')
def revelar(link_hash):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    # Busca quem é a pessoa dona do link
    c.execute("SELECT nome, amigo_id FROM participantes WHERE link_hash = ?", (link_hash,))
    pessoa = c.fetchone()
    
    if not pessoa or not pessoa[1]:
        return "Link inválido ou sorteio ainda não realizado."
    
    # Busca o nome do amigo secreto sorteado
    c.execute("SELECT nome FROM participantes WHERE id = ?", (pessoa[1],))
    amigo = c.fetchone()
    conn.close()
    
    return render_template_string(TEMPLATE_REVELAR, meu_nome=pessoa[0], amigo_nome=amigo[0])

@app.route('/resetar', methods=['POST'])
def resetar():
    """Limpa tudo para começar um novo evento"""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM participantes")
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
