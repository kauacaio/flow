import sqlite3

def add_policy_history_table():
    conn = sqlite3.connect('greennflow_v6.db')
    cursor = conn.cursor()

    try:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS policy_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                policy_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                old_content TEXT,
                new_content TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (policy_id) REFERENCES policies (id),
                FOREIGN KEY (user_id) REFERENCES users (id)
            );
        ''')
        print("Tabela 'policy_history' criada com sucesso.")
        conn.commit()
    except sqlite3.OperationalError as e:
        print(f"Erro ao criar a tabela: {e}")
    finally:
        conn.close()

if __name__ == '__main__':
    add_policy_history_table()