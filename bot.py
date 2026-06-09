import os
import discord
from discord.ext import commands
import config
import database as db
import asyncio
from aiohttp import web

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix=config.PREFIX, intents=intents, help_command=None)

async def healthcheck(request):
    return web.Response(text="ok")

async def run_http():
    app = web.Application()
    app.router.add_get("/", healthcheck)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

@bot.event
async def on_ready():
    await db.init_db()
    print(f"✅ {bot.user} conectado ({len(bot.guilds)} servidores)")

@bot.command()
@commands.has_permissions(administrator=True)
async def rolpanel(ctx):
    """Crea un panel de roles."""
    await ctx.send("📝 Enviá los roles en formato: `:emoji: @Rol` uno por línea. Escribí `listo` cuando termines.")

    def check(m):
        return m.author == ctx.author and m.channel == ctx.channel

    roles = []
    while True:
        try:
            msg = await bot.wait_for("message", timeout=120.0, check=check)
        except asyncio.TimeoutError:
            await ctx.send("⏰ Tiempo agotado.")
            return

        if msg.content.lower() == "listo":
            break

        parts = msg.content.split()
        if len(parts) < 2:
            await ctx.send("Formato: `:emoji: @Rol`")
            continue

        emoji_raw = parts[0]
        role_text = " ".join(parts[1:])
        role = discord.utils.find(lambda r: r.mention == role_text or r.name == role_text.strip("@"), ctx.guild.roles)

        if not role:
            try:
                role_id = int(role_text.strip("<@&>"))
                role = ctx.guild.get_role(role_id)
            except ValueError:
                pass

        if not role:
            await ctx.send(f"No encontré el rol `{role_text}`")
            continue

        roles.append((emoji_raw, role))

    if not roles:
        await ctx.send("No se agregaron roles.")
        return

    desc = "\n".join(f"{e} → {r.mention}" for e, r in roles)
    embed = discord.Embed(title="🎭 Elegí tus roles", description=desc, color=discord.Color.blue())
    panel = await ctx.send(embed=embed)

    for emoji_raw, role in roles:
        await panel.add_reaction(emoji_raw)
        await db.add_reaction_role(ctx.guild.id, ctx.channel.id, panel.id, emoji_raw, role.id)

    await ctx.send(f"✅ Panel creado en {panel.jump_url}")

@bot.command()
@commands.has_permissions(administrator=True)
async def addrol(ctx, emoji: str, role: discord.Role, *, panel_url: str = None):
    """Agrega un rol a un panel existente."""
    if panel_url:
        parts = panel_url.split("/")
        message_id = int(parts[-1])
        channel_id = int(parts[-2])
        channel = ctx.guild.get_channel(channel_id)
    else:
        await ctx.send("Usá: `!addrol :emoji: @Rol https://discord.com/channels/.../mensaje`")
        return

    try:
        msg = await channel.fetch_message(message_id)
    except discord.NotFound:
        await ctx.send("No encontré ese mensaje.")
        return

    await msg.add_reaction(emoji)
    await db.add_reaction_role(ctx.guild.id, channel.id, msg.id, emoji, role.id)
    await ctx.send(f"✅ {emoji} → {role.mention} agregado al panel.")

@bot.command()
@commands.has_permissions(administrator=True)
async def delrol(ctx, emoji: str, *, panel_url: str = None):
    """Elimina un rol de un panel."""
    if not panel_url:
        await ctx.send("Usá: `!delrol :emoji: https://discord.com/channels/.../mensaje`")
        return
    parts = panel_url.split("/")
    message_id = int(parts[-1])
    await db.remove_reaction_role(message_id, emoji)
    await ctx.send(f"✅ {emoji} eliminado del panel.")

@bot.command()
@commands.has_permissions(administrator=True)
async def rolclean(ctx, max_reactions: int = 50):
    """Limpia TODAS las reacciones de un mensaje de roles."""
    await ctx.send("📎 Pegá la URL del mensaje del panel:")
    try:
        msg = await bot.wait_for("message", timeout=30.0, check=lambda m: m.author == ctx.author and m.channel == ctx.channel)
    except asyncio.TimeoutError:
        return
    parts = msg.content.split("/")
    channel_id = int(parts[-2])
    message_id = int(parts[-1])
    channel = ctx.guild.get_channel(channel_id)
    if not channel:
        await ctx.send("Canal no encontrado.")
        return
    try:
        panel_msg = await channel.fetch_message(message_id)
    except discord.NotFound:
        await ctx.send("Mensaje no encontrado.")
        return
    await panel_msg.clear_reactions()
    roles = await db.get_reaction_roles(panel_msg.id)
    for rr in roles:
        await panel_msg.add_reaction(rr["emoji"])
    await ctx.send("✅ Reacciones re-agregadas.")

@bot.command()
async def roles(ctx):
    """Muestra los roles del usuario."""
    roles = [r.mention for r in ctx.author.roles if r.name != "@everyone"]
    if roles:
        await ctx.send(f"🎭 Tus roles: {', '.join(roles)}")
    else:
        await ctx.send("No tenés roles asignados.")

@commands.Cog.listener()
async def on_raw_reaction_add(payload):
    if payload.user_id == bot.user.id:
        return

    roles = await db.get_reaction_roles(payload.message_id)
    if not roles:
        return

    guild = bot.get_guild(payload.guild_id)
    if not guild:
        return
    member = guild.get_member(payload.user_id)
    if not member:
        return

    for rr in roles:
        if rr["emoji"] == str(payload.emoji) or rr["emoji"] == payload.emoji.name:
            role = guild.get_role(rr["role_id"])
            if role:
                await member.add_roles(role, reason="Reaction role")
            break

@commands.Cog.listener()
async def on_raw_reaction_remove(payload):
    if payload.user_id == bot.user.id:
        return

    roles = await db.get_reaction_roles(payload.message_id)
    if not roles:
        return

    guild = bot.get_guild(payload.guild_id)
    if not guild:
        return
    member = guild.get_member(payload.user_id)
    if not member:
        return

    for rr in roles:
        if rr["emoji"] == str(payload.emoji) or rr["emoji"] == payload.emoji.name:
            role = guild.get_role(rr["role_id"])
            if role:
                await member.remove_roles(role, reason="Reaction role")
            break

@bot.command()
async def help(ctx):
    embed = discord.Embed(title="🎭 RolBot - Comandos", color=discord.Color.blue())
    embed.add_field(name="Administración", value="""
`!rolpanel` — crear panel de roles interactivo
`!addrol :emoji: @Rol <url>` — agregar rol a panel existente
`!delrol :emoji: <url>` — quitar rol de un panel
`!rolclean` — refrescar reacciones de un panel
    """, inline=False)
    embed.add_field(name="Usuarios", value="""
`!roles` — ver tus roles asignados
    """, inline=False)
    await ctx.send(embed=embed)

bot.add_listener(on_raw_reaction_add)
bot.add_listener(on_raw_reaction_remove)

async def main():
    await run_http()
    await bot.start(config.TOKEN)

asyncio.run(main())