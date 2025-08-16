import sqlite3

def update_database():
    conn = sqlite3.connect('greennflow_v6.db')
    cursor = conn.cursor()

    try:
        # Adiciona a coluna chat_id à tabela conversations
        cursor.execute("ALTER TABLE conversations ADD COLUMN chat_id TEXT;")
        print("Coluna 'chat_id' adicionada com sucesso à tabela 'conversations'.")

        # Opcional: Atribui um chat_id padrão para conversas existentes
        cursor.execute("UPDATE conversations SET chat_id = ? WHERE chat_id IS NULL", ('default_chat',))
        print("Conversas existentes atualizadas com um 'chat_id' padrão.")

        conn.commit()
    except sqlite3.OperationalError as e:
        print(f"Erro ao adicionar a coluna: {e}. Provavelmente a coluna já existe.")
    finally:
        conn.close()

if __name__ == '__main__':
    update_database()