import sqlite3

def add_title_column():
    conn = sqlite3.connect('greennflow_v6.db')
    cursor = conn.cursor()

    try:
        cursor.execute("ALTER TABLE conversations ADD COLUMN title TEXT;")
        print("Coluna 'title' adicionada com sucesso à tabela 'conversations'.")
        conn.commit()
    except sqlite3.OperationalError as e:
        print(f"Erro ao adicionar a coluna: {e}. Provavelmente a coluna já existe.")
    finally:
        conn.close()

if __name__ == '__main__':
    add_title_column()