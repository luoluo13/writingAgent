import sqlite3
import json
import os
from datetime import datetime

DB_PATH = "novel_ai.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. 身份锚定 (单用户)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS identity (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        role_name TEXT,
        world_view TEXT,
        style_keywords TEXT,
        system_prompt TEXT
    )''')

    # 2. 小说
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS novels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        total_chapters INTEGER DEFAULT 0,
        status TEXT DEFAULT 'ongoing'
    )''')

    # 3. 章节
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS chapters (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        novel_id INTEGER NOT NULL,
        chapter_num INTEGER NOT NULL,
        title TEXT,
        content TEXT NOT NULL,
        summary TEXT,   -- 章节压缩摘要
        features TEXT,  -- JSON
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (novel_id) REFERENCES novels(id) ON DELETE CASCADE,
        UNIQUE(novel_id, chapter_num)
    )''')

    # 检查 summary 字段是否存在，如果不存在则添加
    cursor.execute("PRAGMA table_info(chapters)")
    columns = [column[1] for column in cursor.fetchall()]
    if 'summary' not in columns:
        cursor.execute("ALTER TABLE chapters ADD COLUMN summary TEXT")

    # 4. 评分记录
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS scores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chapter_id INTEGER,
        prompt_template TEXT,
        temperature REAL,
        score INTEGER CHECK (score BETWEEN 1 AND 5),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE SET NULL
    )''')

    # 5. 高分模板库
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS high_score_templates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        template TEXT UNIQUE,
        avg_score REAL,
        use_count INTEGER DEFAULT 0,
        stable BOOLEAN DEFAULT 0,
        last_used TIMESTAMP
    )''')

    # 6. 用户偏好 (单用户)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_prefs (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        theme_prefs TEXT,      -- JSON
        sentiment_target REAL,
        style_prefs TEXT,      -- JSON
        updated_at TIMESTAMP
    )''')

    # 7. 收敛状态 (单用户)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS convergence_state (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        locked_template_id INTEGER,
        locked_temperature REAL,
        locked_until TIMESTAMP,
        consecutive_high_scores INTEGER DEFAULT 0,
        FOREIGN KEY (locked_template_id) REFERENCES high_score_templates(id)
    )''')

    # 初始化单行表
    cursor.execute("INSERT OR IGNORE INTO identity (id, role_name, world_view, style_keywords, system_prompt) VALUES (1, '', '', '', '')")
    cursor.execute("INSERT OR IGNORE INTO user_prefs (id, theme_prefs, sentiment_target, style_prefs) VALUES (1, '{}', 0.0, '{}')")
    cursor.execute("INSERT OR IGNORE INTO convergence_state (id, consecutive_high_scores) VALUES (1, 0)")

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized.")
