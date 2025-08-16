import os
import sqlite3
import requests
import json
import uuid
from flask import Flask, render_template, redirect, url_for, request, flash, session, jsonify
from flask_bcrypt import Bcrypt
from itsdangerous import URLSafeTimedSerializer
from flask_mail import Mail, Message

# Inicializa o Flask e o Bcrypt
app = Flask(__name__)
app.config['SECRET_KEY'] = 'uma_chave_secreta_muito_segura'
bcrypt = Bcrypt(app)

# Configuração para envio de e-mail com Brevo (Sendinblue)
# IMPORTANTE: Use variáveis de ambiente para segurança!
app.config['MAIL_SERVER'] = 'smtp-relay.brevo.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME', '94d661001@smtp-brevo.com')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD', 'YJB9bnf8aLrFmMET')

mail = Mail(app)
s = URLSafeTimedSerializer(app.config['SECRET_KEY'])

# Função para conectar ao banco de dados
def get_db_connection():
    conn = sqlite3.connect('greennflow_v6.db')
    conn.row_factory = sqlite3.Row
    return conn

# ... (o restante do seu código, começando com as rotas)

# Rota de login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        if user and bcrypt.check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['role'] = user['role']
            flash('Login bem-sucedido!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Nome de utilizador ou senha incorretos.', 'danger')
            return redirect(url_for('login'))
    return render_template('login.html')

# Rota de registo
# Rota de registo
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]
        if user_count == 0:
            role = 'super_admin'
        else:
            role = 'starter'
        try:
            cursor.execute('INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)',
                           (username, email, password_hash, role))
            conn.commit()
            
            # --- NOVO CÓDIGO PARA ENVIAR O E-MAIL DE BOAS-VINDAS ---
            
            # Renderiza o template HTML do e-mail de boas-vindas
            html_body = render_template('welcome_email.html', username=username)
            
            msg = Message('Bem-vindo ao GreennFlow!', sender='kauacaiog@gmail.com', recipients=[email])
            msg.body = f'Olá {username}, bem-vindo ao GreennFlow! Sua jornada de inovação começa agora.' # Versão de texto simples
            msg.html = html_body # Usa o template HTML
            
            mail.send(msg)
            
            # --- FIM DO NOVO CÓDIGO ---
            
            flash('Registo bem-sucedido! Por favor, faça login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Nome de utilizador ou e-mail já existem. Por favor, escolha outro.', 'danger')
        finally:
            conn.close()
    return render_template('register.html')
# Rota do Dashboard
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        flash('Por favor, faça login para aceder a esta página.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    user = conn.execute('SELECT username, role FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    conn.close()
    
    # Acesso negado se o usuário não for 'super_admin' ou 'admin'
    if user['role'] not in ['super_admin', 'admin']:
        flash('Acesso negado. Solicite permissão ao administrador.', 'danger')
        return render_template('unauthorized.html', user=user)
    else:
        return render_template('dashboard.html', user=user)

# Rota de Logout
@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('role', None)
    flash('Você saiu da sua conta com sucesso.', 'success')
    return redirect(url_for('login'))


# Rota para o chat com a IA
@app.route('/chat', methods=['POST'])
def chat():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    user_question = data.get('question')
    chat_id = data.get('chat_id')
    mode = data.get('mode', 'default')

    if not user_question:
        return jsonify({'error': 'Question is required'}), 400

    conn = get_db_connection()
    
    # URL e Chave da API Externa (Substitua pela sua)
    # Exemplo com OpenAI:
    api_url = "https://api.openai.com/v1/chat/completions"
    api_key = os.environ.get("OPENAI_API_KEY")

    if mode == 'ideas':
        persona_prompt = {"role": "system", "content": "Você é o Flow, um assistente criativo e seu objetivo é ajudar o usuário a desenvolver uma ideia. Faça perguntas, ofereça sugestões e ajude a estruturar o pensamento do usuário. Comece perguntando sobre o conceito da ideia."}
        messages = [persona_prompt, {"role": "user", "content": "iniciar Flow de Ideias"}]
        
    else: # Modo padrão (políticas)
        keywords = user_question.lower().split()
        query_parts = [f"keywords LIKE '%{keyword}%' OR topic LIKE '%{keyword}%' OR content LIKE '%{keyword}%'" for keyword in keywords]
        sql_query = "SELECT topic, content FROM policies WHERE " + " OR ".join(query_parts) + " LIMIT 5"
        related_policies = conn.execute(sql_query).fetchall()
        
        persona_prompt = {"role": "system", "content": "Você é o Flow, um assistente de TI simpático e prestativo da empresa Greenn. Sua principal função é fornecer informações precisas com base nos documentos de política da empresa. Responda de forma amigável. Se a informação não estiver disponível nos documentos fornecidos, informe educadamente que não encontrou a informação e sugira que o usuário entre em contato com o departamento de TI."}

        context = ""
        if related_policies:
            context = "Com base nas seguintes informações de políticas da empresa:\n\n"
            for i, policy in enumerate(related_policies):
                context += f"Política {i+1}: {policy['topic']}\n"
                context += f"Conteúdo: {policy['content']}\n\n"
            messages = [persona_prompt, {"role": "user", "content": f"{context}\n\nResponda à seguinte pergunta do utilizador, usando o contexto acima. {user_question}"}]
        else:
            messages = [persona_prompt, {"role": "user", "content": user_question}]
    
    try:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
        
        payload = {
            "model": "gpt-3.5-turbo", # ou outro modelo como "gpt-4"
            "messages": messages,
            "temperature": 0.7
        }
        
        response = requests.post(api_url, headers=headers, data=json.dumps(payload))
        response.raise_for_status()
        ai_response_data = response.json()
        ai_response = ai_response_data['choices'][0]['message']['content']

        if not chat_id:
            chat_id = str(uuid.uuid4())
            title_prompt = "Gere um título curto e descritivo para a seguinte conversa. O título deve ter no máximo 5 palavras e ser em português."
            title_payload = {
                "model": "gpt-3.5-turbo",
                "messages": [{"role": "system", "content": title_prompt}, {"role": "user", "content": user_question}],
                "temperature": 0.7
            }
            title_response = requests.post(api_url, headers=headers, data=json.dumps(title_payload))
            title_data = title_response.json()
            chat_title = title_data['choices'][0]['message']['content'].strip().replace('"', '')
            
            conn.execute('INSERT INTO conversations (user_id, user_question, assistant_response, chat_id, title) VALUES (?, ?, ?, ?, ?)',
                         (session['user_id'], user_question, ai_response, chat_id, chat_title))
            conn.commit()
            conn.close()

            return jsonify({'response': ai_response, 'chat_id': chat_id, 'title': chat_title})
        
        else:
            conn.execute('INSERT INTO conversations (user_id, user_question, assistant_response, chat_id) VALUES (?, ?, ?, ?)',
                         (session['user_id'], user_question, ai_response, chat_id))
            conn.commit()
            conn.close()
            return jsonify({'response': ai_response})
    
    except requests.exceptions.RequestException as e:
        return jsonify({'error': f'Erro ao comunicar com a IA: {e}'}), 500

# Rotas de gestão de utilizadores (com modais)
@app.route('/user_management')
def user_management():
    if 'user_id' not in session:
        flash('Por favor, faça login para aceder a esta página.', 'danger')
        return redirect(url_for('login'))

    conn = get_db_connection()
    user = conn.execute('SELECT username, role FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    
    if user['role'] not in ['super_admin', 'admin']:
        return render_template('unauthorized.html', user=user)

    users = conn.execute('SELECT id, username, role, created_at FROM users').fetchall()
    conn.close()
    return render_template('user_management.html', users=users, user=user)

@app.route('/add_user', methods=['POST'])
def add_user():
    if 'user_id' not in session or session['role'] not in ['super_admin', 'admin']:
        return jsonify({'success': False, 'message': 'Acesso negado.'}), 403
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    role = data.get('role')
    if not username or not password or not role:
        return jsonify({'success': False, 'message': 'Todos os campos são obrigatórios.'}), 400
    password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
    conn = get_db_connection()
    try:
        conn.execute('INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)',
                     (username, password_hash, role))
        conn.commit()
        return jsonify({'success': True, 'message': f'Usuário {username} adicionado com sucesso!'})
    except sqlite3.IntegrityError:
        return jsonify({'success': False, 'message': 'Nome de utilizador já existe.'}), 409
    finally:
        conn.close()

@app.route('/edit_user', methods=['POST'])
def edit_user():
    if 'user_id' not in session or session['role'] not in ['super_admin', 'admin']:
        return jsonify({'success': False, 'message': 'Acesso negado.'}), 403
    data = request.get_json()
    user_id = data.get('id')
    username = data.get('username')
    role = data.get('role')
    password = data.get('password')
    conn = get_db_connection()
    try:
        if password:
            password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
            conn.execute('UPDATE users SET username = ?, role = ?, password_hash = ? WHERE id = ?',
                         (username, role, password_hash, user_id))
        else:
            conn.execute('UPDATE users SET username = ?, role = ? WHERE id = ?',
                         (username, role, user_id))
        conn.commit()
        return jsonify({'success': True, 'message': 'Utilizador atualizado com sucesso!'})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': f'Erro no banco de dados: {e}'}), 500
    finally:
        conn.close()

@app.route('/delete_user', methods=['POST'])
def delete_user():
    if 'user_id' not in session or session['role'] not in ['super_admin', 'admin']:
        return jsonify({'success': False, 'message': 'Acesso negado.'}), 403
    data = request.get_json()
    user_id = data.get('id')
    if user_id == session['user_id']:
        return jsonify({'success': False, 'message': 'Não pode apagar a sua própria conta.'}), 400
    conn = get_db_connection()
    try:
        conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()
        return jsonify({'success': True, 'message': 'Utilizador apagado com sucesso!'})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': f'Erro no banco de dados: {e}'}), 500
    finally:
        conn.close()

# Rotas de gestão de políticas
@app.route('/admin_panel')
def admin_panel():
    if 'user_id' not in session:
        flash('Por favor, faça login para aceder a esta página.', 'danger')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    user = conn.execute('SELECT username, role FROM users WHERE id = ?', (session['user_id'],)).fetchone()

    if user['role'] not in ['super_admin', 'admin']:
        return render_template('unauthorized.html', user=user)

    policies = conn.execute('SELECT * FROM policies').fetchall()
    conn.close()
    return render_template('admin_panel.html', policies=policies, user=user)

@app.route('/add_policy', methods=['POST'])
def add_policy():
    if 'user_id' not in session or session['role'] not in ['super_admin', 'admin']:
        return jsonify({'success': False, 'message': 'Acesso negado.'}), 403
    data = request.get_json()
    topic = data.get('topic')
    keywords = data.get('keywords')
    content = data.get('content')
    if not topic or not content:
        return jsonify({'success': False, 'message': 'Tópico e conteúdo são obrigatórios.'}), 400
    conn = get_db_connection()
    try:
        conn.execute('INSERT INTO policies (topic, keywords, content) VALUES (?, ?, ?)',
                     (topic, keywords, content))
        conn.commit()
        return jsonify({'success': True, 'message': 'Política adicionada com sucesso!'})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': f'Erro no banco de dados: {e}'}), 500
    finally:
        conn.close()

@app.route('/edit_policy', methods=['POST'])
def edit_policy():
    if 'user_id' not in session or session['role'] not in ['super_admin', 'admin']:
        return jsonify({'success': False, 'message': 'Acesso negado.'}), 403
    data = request.get_json()
    policy_id = data.get('id')
    topic = data.get('topic')
    keywords = data.get('keywords')
    content = data.get('content')
    if not topic or not content:
        return jsonify({'success': False, 'message': 'Tópico e conteúdo são obrigatórios.'}), 400
    conn = get_db_connection()
    try:
        conn.execute('UPDATE policies SET topic = ?, keywords = ?, content = ? WHERE id = ?',
                     (topic, keywords, content, policy_id))
        conn.commit()
        return jsonify({'success': True, 'message': 'Política atualizada com sucesso!'})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': f'Erro no banco de dados: {e}'}), 500
    finally:
        conn.close()

@app.route('/delete_policy', methods=['POST'])
def delete_policy():
    if 'user_id' not in session or session['role'] not in ['super_admin', 'admin']:
        return jsonify({'success': False, 'message': 'Acesso negado.'}), 403
    data = request.get_json()
    policy_id = data.get('id')
    conn = get_db_connection()
    try:
        conn.execute('DELETE FROM policies WHERE id = ?', (policy_id,))
        conn.commit()
        return jsonify({'success': True, 'message': 'Política apagada com sucesso!'})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': f'Erro no banco de dados: {e}'}), 500
    finally:
        conn.close()

# Rota para dados do Dashboard avançado (apenas para admins)
@app.route('/dashboard_data')
def dashboard_data():
    if 'user_id' not in session or session['role'] not in ['super_admin', 'admin']:
        return jsonify({'error': 'Acesso negado'}), 403
    conn = get_db_connection()
    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_conversations = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
    query_by_day = """
        SELECT
            CASE strftime('%w', created_at)
                WHEN '0' THEN 'Domingo'
                WHEN '1' THEN 'Segunda'
                WHEN '2' THEN 'Terça'
                WHEN '3' THEN 'Quarta'
                WHEN '4' THEN 'Quinta'
                WHEN '5' THEN 'Sexta'
                WHEN '6' THEN 'Sábado'
            END as day_of_week,
            COUNT(*) as count
        FROM conversations
        GROUP BY day_of_week
        ORDER BY day_of_week;
    """
    by_day_data = conn.execute(query_by_day).fetchall()
    query_by_user = """
        SELECT
            u.username,
            COUNT(c.id) as count
        FROM conversations c
        JOIN users u ON c.user_id = u.id
        GROUP BY u.username
        ORDER BY count DESC
        LIMIT 5;
    """
    by_user_data = conn.execute(query_by_user).fetchall()
    conn.close()
    by_day_labels = [row['day_of_week'] for row in by_day_data]
    by_day_counts = [row['count'] for row in by_day_data]
    by_user_labels = [row['username'] for row in by_user_data]
    by_user_counts = [row['count'] for row in by_user_data]
    return jsonify({
        'total_users': total_users,
        'total_conversations': total_conversations,
        'by_day_labels': by_day_labels,
        'by_day_counts': by_day_counts,
        'by_user_labels': by_user_labels,
        'by_user_counts': by_user_counts
    })

# Nova rota para buscar todas as conversas (para a tabela)
@app.route('/conversations')
def get_conversations():
    if 'user_id' not in session or session['role'] not in ['super_admin', 'admin']:
        return jsonify({'error': 'Acesso negado'}), 403
    conn = get_db_connection()
    conversations = conn.execute("""
        SELECT
            c.id, u.username, c.user_question, c.assistant_response, c.created_at
        FROM conversations c
        JOIN users u ON c.user_id = u.id
        ORDER BY c.created_at DESC
    """).fetchall()
    conn.close()
    conversations_list = [dict(row) for row in conversations]
    return jsonify(conversations_list)

# Rota para Apagar um Chat inteiro
@app.route('/delete_chat/<string:chat_id>', methods=['POST'])
def delete_chat(chat_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    conn = get_db_connection()
    try:
        conn.execute('DELETE FROM conversations WHERE user_id = ? AND chat_id = ?',
                     (session['user_id'], chat_id))
        conn.commit()
        return jsonify({'success': True, 'message': 'Chat apagado com sucesso.'})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': f'Erro no banco de dados: {e}'}), 500
    finally:
        conn.close()

        # Nova rota para a landing page
@app.route('/landing')
def landing_page():
    return render_template('landing_page.html')

# Rota principal (agora com verificação de login)
# Rota principal (agora com verificação de login)
@app.route('/', defaults={'chat_id': None})
@app.route('/chat/<string:chat_id>')
def index(chat_id):
    # Verifica se o usuário NÃO está logado.
    # Se não estiver, redireciona para a landing page.
    if 'user_id' not in session:
        return redirect(url_for('landing_page'))

    # Se o usuário estiver logado, o código continua a renderizar a tela de chat.
    conn = get_db_connection()
    user_id = session['user_id']
    user = conn.execute('SELECT username, role FROM users WHERE id = ?', (user_id,)).fetchone()
    
    conversations = []
    if chat_id:
        conversations = conn.execute(
            'SELECT user_question, assistant_response FROM conversations WHERE user_id = ? AND chat_id = ? ORDER BY created_at ASC',
            (user_id, chat_id)
        ).fetchall()
        
    all_chats = conn.execute(
        'SELECT DISTINCT chat_id, title FROM conversations WHERE user_id = ? ORDER BY created_at DESC',
        (user_id,)
    ).fetchall()
    
    conn.close()
    
    return render_template('index.html', conversations=conversations, current_chat_id=chat_id, all_chats=all_chats, user=user)

    # Rota de login para administradores
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        
        # Verifica se o usuário existe, a senha está correta e a permissão é de admin
        if user and bcrypt.check_password_hash(user['password_hash'], password) and user['role'] in ['admin', 'super_admin']:
            session['user_id'] = user['id']
            session['role'] = user['role']
            flash('Login de administrador bem-sucedido!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Acesso negado. Credenciais inválidas ou permissão insuficiente.', 'danger')
            return redirect(url_for('admin_login'))
            
    return render_template('admin_login.html')

    # Rota para solicitar a redefinição de senha
# Rota para solicitar a redefinição de senha
@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()
        
        if user:
            token = s.dumps(email, salt='password-reset-salt')
            link = url_for('reset_password', token=token, _external=True)

            # Renderiza o template HTML do e-mail
            html_body = render_template('password_reset_email.html', link=link)

            msg = Message('Redefinição de Senha', sender='kauacaiog@gmail.com', recipients=[email])
            msg.html = html_body # Usa o template HTML

            mail.send(msg)
            flash('Um e-mail com as instruções foi enviado.', 'success')
            return redirect(url_for('login'))
        else:
            flash('E-mail não encontrado.', 'danger')
            return redirect(url_for('forgot_password'))
    
    return render_template('forgot_password.html')

# Rota para redefinir a senha com o token
@app.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    try:
        email = s.loads(token, salt='password-reset-salt', max_age=3600)  # Token expira em 1 hora
    except:
        flash('O link de redefinição de senha é inválido ou expirou.', 'danger')
        return redirect(url_for('forgot_password'))
        
    if request.method == 'POST':
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        if password != confirm_password:
            flash('As senhas não coincidem.', 'danger')
            return render_template('reset_password.html', token=token)

        password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        conn = get_db_connection()
        conn.execute('UPDATE users SET password_hash = ? WHERE email = ?', (password_hash, email))
        conn.commit()
        conn.close()
        
        flash('Sua senha foi redefinida com sucesso!', 'success')
        return redirect(url_for('login'))
    
    return render_template('reset_password.html', token=token)

if __name__ == '__main__':
    app.run(debug=True)