import discord
import os
from discord.ext import commands
from datetime import timedelta

# ---------- CONFIG ----------
PREFIX = "+"
FOUNDER_ROLE = "GÉRANT"
BLACKLIST_FILE = "blacklist.txt"
BASE_ROLE = "LE PEUPLE"  # 🔁 nom EXACT du rôle de base

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.presences = True  # 🔥 OBLIGATOIRE POUR LES STATUS

bot = commands.Bot(command_prefix=PREFIX, intents=intents)

# ---------- UTILS ----------
def is_founder(member):
    return any(role.name == FOUNDER_ROLE for role in member.roles)

def is_blacklisted(user_id):
    try:
        with open(BLACKLIST_FILE, "r") as f:
            return str(user_id) in f.read()
    except FileNotFoundError:
        return False

# ---------- READY ----------
@bot.event
async def on_ready():
    print(f"[BOT] Connecté en tant que {bot.user}")

# ---------- BLOCK BLACKLIST ----------
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if is_blacklisted(message.author.id):
        await message.delete()
        print(f"[BLACKLIST] Message supprimé de {message.author}")
        return

    await bot.process_commands(message)

# ---------- AUTO-BAN DES BLACKLISTÉS ----------
@bot.event
async def on_member_join(member):
    if is_blacklisted(member.id):
        await member.ban(reason="Blacklist")
        print(f"[AUTO-BAN] {member} re-banni (blacklist)")

# ---------- TEMP MUTE ----------
@bot.command()
async def tempmute(ctx, members: commands.Greedy[discord.Member] = None, time: str = None, *, reason: str = None):
    if not is_founder(ctx.author):
        print(f"[DENIED] {ctx.author} a tenté +tempmute")
        return

    if not members or not time:
        print("[ERROR] Utilisation : +tempmute @user(s) 40m raison")
        return

    # --- PARSE DU TEMPS ---
    unit = time[-1].lower()
    value = time[:-1]

    if not value.isdigit() or unit not in ["s", "m", "h", "j"]:
        print("[ERROR] Format temps invalide")
        return

    value = int(value)

    if unit == "s":
        seconds = value
    elif unit == "m":
        seconds = value * 60
    elif unit == "h":
        seconds = value * 3600
    elif unit == "j":
        seconds = value * 86400

    duration = discord.utils.utcnow() + timedelta(seconds=seconds)

    # --- TIMEOUT ---
    muted_users = []
    for member in members:
        try:
            await member.timeout(duration, reason=reason)
            muted_users.append(member)
        except Exception as e:
            print(f"[ERROR] Impossible de mute {member} : {e}")

    if not muted_users:
        return

    mentions = ", ".join(member.mention for member in muted_users)
    verb = "a" if len(muted_users) == 1 else "ont"

    reason_text = f" | Raison : {reason}" if reason else ""

    message = f"{mentions} {verb} été timeout **{time}**{reason_text}"

    print(f"[TEMPMUTE] {message} par {ctx.author}")
    await ctx.send(message)

# ---------- UNMUTE ----------
@bot.command()
async def unmute(ctx, members: commands.Greedy[discord.Member]):
    if not is_founder(ctx.author):
        print(f"[DENIED] {ctx.author} a tenté +unmute")
        return

    if not members:
        return

    unmuted = []
    for member in members:
        try:
            await member.timeout(None)
            unmuted.append(member)
        except Exception as e:
            print(f"[ERROR] Impossible d'unmute {member} : {e}")

    if not unmuted:
        return

    mentions = ", ".join(m.mention for m in unmuted)
    verb = "a" if len(unmuted) == 1 else "ont"

    msg = f"{mentions} {verb} été untimeout"
    print(f"[UNMUTE] {msg} par {ctx.author}")
    await ctx.send(msg)

# ---------- BAN ----------
@bot.command()
async def ban(ctx, member: discord.Member = None, *, reason=None):
    if not is_founder(ctx.author):
        print(f"[DENIED] {ctx.author} a tenté +ban")
        return

    if member is None:
        print("[ERROR] Utilisation : +ban @user raison")
        return

    await member.ban(reason=reason or "Aucune raison")
    print(f"[BAN] {member} banni par {ctx.author} | Raison: {reason}")

# ---------- BLACKLIST ----------
@bot.command()
async def bl(ctx, member: discord.Member = None):
    if not is_founder(ctx.author):
        print(f"[DENIED] {ctx.author} a tenté +bl")
        return

    if member is None:
        print("[ERROR] Utilisation : +bl @user")
        return

    with open(BLACKLIST_FILE, "a") as f:
        f.write(f"{member.id}\n")

    await member.ban(reason="Blacklist")
    print(f"[BLACKLIST] {member} blacklisté et banni par {ctx.author}")

# ---------- UNBLACKLIST ----------
@bot.command()
async def unbl(ctx, member: discord.Member = None):
    if not is_founder(ctx.author):
        print(f"[DENIED] {ctx.author} a tenté +unbl")
        return

    if member is None:
        print("[ERROR] Utilisation : +unbl @user")
        return

    # Retirer de la blacklist
    try:
        with open(BLACKLIST_FILE, "r") as f:
            lines = f.readlines()

        with open(BLACKLIST_FILE, "w") as f:
            for line in lines:
                if line.strip() != str(member.id):
                    f.write(line)

        print(f"[UNBLACKLIST] {member} retiré de la blacklist par {ctx.author}")

    except FileNotFoundError:
        print("[ERROR] blacklist.txt introuvable")

    # Déban
    try:
        await ctx.guild.unban(member)
        print(f"[UNBAN] {member} débanni du serveur")
    except discord.NotFound:
        print(f"[INFO] {member} n'était pas banni")

# ---------- SNIPE ----------
sniped_messages = {}

@bot.event
async def on_message_delete(message):
    if message.author.bot:
        return
    sniped_messages[message.channel.id] = message
    print(f"[DELETE] Message supprimé de {message.author}")

@bot.command()
async def snipe(ctx):
    msg = sniped_messages.get(ctx.channel.id)
    if not msg:
        return

    print(f"[SNIPE] {msg.author} | {msg.content}")

    embed = discord.Embed(
        description=msg.content,
        color=0xFF0000  # rouge
    )

    embed.set_author(
        name=f"{msg.author}",
        icon_url=msg.author.display_avatar.url
    )

    embed.set_footer(
        text=msg.created_at.strftime("%d/%m/%Y • %H:%M:%S")
    )

    await ctx.send(embed=embed)

# ---------- CLEAR USER (SILENCIEUX / SAFE) ----------
@bot.command()
async def clear(ctx, member: discord.Member = None, limit: int = 1000):
    if not is_founder(ctx.author):
        print(f"[DENIED] {ctx.author} a tenté +clear")
        return

    if member is None:
        print("[ERROR] Utilisation : +clear @user")
        return

    def check(message):
        return message.author == member

    deleted = await ctx.channel.purge(
        limit=limit,
        check=check,
        bulk=True
    )

    # LOG CONSOLE UNIQUEMENT
    print(f"[CLEAR] {len(deleted)} messages supprimés de {member} par {ctx.author}")

# ---------- PIC (AVATAR) ----------
@bot.command()
async def pic(ctx, member: discord.Member = None):
    if member is None:
        return

    avatar = member.display_avatar.url

    print(f"[PIC] {member} avatar demandé par {ctx.author}")

    embed = discord.Embed(
        title=f"**{member}**",
        color=0x000000  # noir pur
    )
    embed.set_image(url=avatar)

    await ctx.send(embed=embed)

# ---------- BANNER ----------
@bot.command()
async def banner(ctx, member: discord.Member = None):
    if member is None:
        return

    try:
        user = await bot.fetch_user(member.id)
        banner = user.banner

        if not banner:
            return

        print(f"[BANNER] {user} banner demandé par {ctx.author}")

        embed = discord.Embed(
            title=f"**{user}**",
            color=0x000000  # noir pur
        )
        embed.set_image(url=banner.url)

        await ctx.send(embed=embed)

    except Exception as e:
        print(f"[ERROR BANNER] {e}")

# ---------- LCStats ----------
@bot.command()
async def LCstats(ctx):
    if not is_founder(ctx.author):
        print(f"[DENIED] {ctx.author} a tenté +LCstats")
        return

    guild = ctx.guild

    total_members = guild.member_count
    online_members = sum(
        1 for m in guild.members
        if m.status in (discord.Status.online, discord.Status.idle, discord.Status.dnd)
    )
    voice_members = sum(
        len(vc.members) for vc in guild.voice_channels
    )
    boosts = guild.premium_subscription_count or 0

    # CMD log
    print(f"[STATS] Membres={total_members} En ligne={online_members} Vocal={voice_members} Boosts={boosts}")

    # 🔥 Récupération des emojis du serveur
    membre = discord.utils.get(guild.emojis, name="membre") or "👥"
    enligne = discord.utils.get(guild.emojis, name="enligne") or "🌐"
    vocal = discord.utils.get(guild.emojis, name="vocal") or "🔊"
    boost = discord.utils.get(guild.emojis, name="Boost") or "💎"

    embed = discord.Embed(
        title="LC-Stats",
        color=0x2B2D31
    )

    embed.add_field(name=f"{membre} Membres", value=str(total_members), inline=False)
    embed.add_field(name=f"{enligne} Membres en ligne", value=str(online_members), inline=False)
    embed.add_field(name=f"{vocal} Membres en vocal", value=str(voice_members), inline=False)
    embed.add_field(name=f"{boost} Nombre de boosts", value=str(boosts), inline=False)

    await ctx.send(embed=embed)

# ---------- ADDROLE ----------
@bot.command()
async def addrole(ctx, role: discord.Role = None, members: commands.Greedy[discord.Member] = None):
    if not is_founder(ctx.author):
        print(f"[DENIED] {ctx.author} a tenté +addrole")
        return

    if role is None or not members:
        return

    for member in members:
        try:
            await member.add_roles(role)
            print(f"[ADDROLE] {role.name} ajouté à {member}")
        except Exception as e:
            print(f"[ERROR] addrole {member} : {e}")

    mentions = ", ".join(m.mention for m in members)
    await ctx.send(f"{role.mention} ajouté à {mentions}")

# ---------- DELROLE ----------
@bot.command()
async def delrole(ctx, role: discord.Role = None, members: commands.Greedy[discord.Member] = None):
    if not is_founder(ctx.author):
        print(f"[DENIED] {ctx.author} a tenté +delrole")
        return

    if role is None or not members:
        return

    for member in members:
        try:
            await member.remove_roles(role)
            print(f"[DELROLE] {role.name} retiré de {member}")
        except Exception as e:
            print(f"[ERROR] delrole {member} : {e}")

    mentions = ", ".join(m.mention for m in members)
    await ctx.send(f"{role.mention} retiré de {mentions}")

# ---------- DERANK ----------
@bot.command()
async def derank(ctx, member: discord.Member = None):
    if not is_founder(ctx.author):
        print(f"[DENIED] {ctx.author} a tenté +derank")
        return

    if member is None:
        print("[ERROR] Utilisation : +derank @user")
        return

    guild = ctx.guild
    base_role = discord.utils.get(guild.roles, name=BASE_ROLE)

    if not base_role:
        print(f"[ERROR] Rôle de base '{BASE_ROLE}' introuvable")
        return

    try:
        # Supprimer tous les rôles sauf @everyone
        roles_to_remove = [
            role for role in member.roles
            if role != guild.default_role
        ]

        if roles_to_remove:
            await member.remove_roles(*roles_to_remove, reason="Derank")

        # Ajouter le rôle de base
        await member.add_roles(base_role, reason="Derank")

        print(f"[DERANK] {member} derank par {ctx.author}")

    except Exception as e:
        print(f"[ERROR DERANK] {e}")

# ---------- START ----------

bot.run(os.getenv("DISCORD_TOKEN"))

