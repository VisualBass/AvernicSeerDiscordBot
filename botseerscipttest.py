import discord
from discord.ext import commands, tasks
import aiohttp
import asyncio
import os
from datetime import datetime, timezone

# --- CONFIGURATION ---
LEADERBOARD_CHANNEL_ID = 1468477332233650359
HYDRATION_CHANNEL_ID = 1330289273471111212
COMPETITION_ID = 124907
LB_UPDATE_MINUTES = 10
HYDRATION_MINUTES = 60

# --- TOKEN LOADER ---
def load_token():
    try:
        with open("login.key.txt", "r") as f:
            content = f.read().strip()
            # If your file has "" at the start, this cleans it:
            if "]" in content:
                return content.split("]")[-1].strip()
            return content
    except FileNotFoundError:
        print("❌ ERROR: 'key.txt' not found.")
        return None

TOKEN = load_token()

intents = discord.Intents.default()
intents.message_content = True 
intents.members = True 

bot = commands.Bot(command_prefix='!', intents=intents)

# --- WISE OLD MAN API ---
async def fetch_wom_data():
    url = f"https://api.wiseoldman.net/v2/competitions/{COMPETITION_ID}"
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            if resp.status == 200: return await resp.json()
            return None

# --- TASK: LEADERBOARD ---
@tasks.loop(minutes=LB_UPDATE_MINUTES)
async def update_leaderboard():
    await bot.wait_until_ready()
    channel = bot.get_channel(LEADERBOARD_CHANNEL_ID)
    if not channel: return

    data = await fetch_wom_data()
    if not data: return

    participants = sorted(data.get('participations', []), key=lambda x: x['progress']['gained'], reverse=True)
    title = data.get('title', 'Avernic Competition')

    embed = discord.Embed(
        title=f"{title}",
        url=f"https://wiseoldman.net/competitions/{COMPETITION_ID}",
        description=f"**Current Standings (Top 100)**\n*Updates every {LB_UPDATE_MINUTES}m*",
        color=0x990000,
        timestamp=datetime.now(timezone.utc)
    )

    def get_chunk(start, end):
        text = ""
        for i, p in enumerate(participants[start:end], start + 1):
            name = p['player']['displayName']
            gained = p['progress']['gained']
            medal = "🥇 " if i == 1 else "🥈 " if i == 2 else "🥉 " if i == 3 else f"`{i:2}.` "
            text += f"{medal}**{name}**: {gained:,}\n"
        return text or "..."

    spacer = "\u200b"
    embed.add_field(name="Current Ranks", value=get_chunk(0, 25), inline=False)
    for start in [25, 50, 75]:
        embed.add_field(name=spacer, value=get_chunk(start, start+25), inline=False)

    embed.set_footer(text="Avernic Overseer")

    try:
        async for message in channel.history(limit=20):
            if message.author == bot.user:
                await message.edit(embed=embed)
                return
        await channel.send(embed=embed)
    except Exception as e:
        print(f"LB Error: {e}")

# --- TASK: HYDRATION ---
@tasks.loop(minutes=HYDRATION_MINUTES)
async def hydration_reminder():
    await bot.wait_until_ready()
    channel = bot.get_channel(HYDRATION_CHANNEL_ID)
    if not channel: return

    reminder_embed = discord.Embed(
        title="💧 Hydration Reminder",
        description=(
            "Health guidelines recommend drinking **4–8oz (120–240ml)** "
            "of water every **20–30 minutes** during long sessions.\n\n"
            "*Message removes in 30 seconds.*"
        ),
        color=0x3498db,
        timestamp=datetime.now(timezone.utc)
    )

    try:
        await channel.send(embed=reminder_embed, delete_after=30)
    except Exception as e:
        print(f"Hydration Error: {e}")

@bot.event
async def on_ready():
    print(f'--- Avernic Overseer ONLINE ---')
    if not update_leaderboard.is_running():
        update_leaderboard.start()
    if not hydration_reminder.is_running():
        hydration_reminder.start()

# --- RUN BOT ---
if TOKEN:
    try:
        bot.run(TOKEN)
    except Exception as e:
        print(f"❌ LOGIN FAILED: {e}")