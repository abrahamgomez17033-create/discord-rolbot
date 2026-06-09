import aiosqlite
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "rolbot.db")

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS reaction_roles (
                guild_id INTEGER,
                channel_id INTEGER,
                message_id INTEGER,
                emoji TEXT,
                role_id INTEGER,
                PRIMARY KEY (message_id, emoji)
            )
        """)
        await db.commit()

async def add_reaction_role(guild_id, channel_id, message_id, emoji, role_id):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO reaction_roles (guild_id, channel_id, message_id, emoji, role_id) VALUES (?, ?, ?, ?, ?)",
            (guild_id, channel_id, message_id, emoji, role_id)
        )
        await db.commit()

async def remove_reaction_role(message_id, emoji):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM reaction_roles WHERE message_id = ? AND emoji = ?",
            (message_id, emoji)
        )
        await db.commit()

async def get_reaction_roles(message_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM reaction_roles WHERE message_id = ?",
            (message_id,)
        )
        return await cursor.fetchall()

async def get_all_reaction_roles():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM reaction_roles")
        return await cursor.fetchall()