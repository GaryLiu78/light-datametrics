import sqlite3
from config import DB_PATH, BASE


def main():
    schema = (BASE / 'schema.sql').read_text(encoding='utf-8')
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(schema)
    conn.commit()
    conn.close()
    print(f'DB initialized: {DB_PATH}')


if __name__ == '__main__':
    main()
