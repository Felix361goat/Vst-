CREATE TABLE IF NOT EXISTS tasks(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    due_date TEXT, due_time TEXT DEFAULT '',
    done INTEGER DEFAULT 0, done_at TEXT,
    notes TEXT DEFAULT '',
    source TEXT DEFAULT 'manuell',          -- manuell | sprache | claude
    archived INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS tasks_due ON tasks(done, due_date);
