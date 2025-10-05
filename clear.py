import discord
import os
import asyncio
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("TOKEN")  # or paste token directly

class WipeBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = discord.app_commands.CommandTree(self)

    async def on_ready(self):
        print(f"🟢 Logged in as {self.user} ({self.user.id})")

        # clear GLOBAL commands
        print("🔄 Clearing GLOBAL commands…")
        self.tree.clear_commands(guild=None)
        await self.tree.sync()
        print("✅ Global commands wiped.")

        # clear commands in EVERY guild the bot is in
        for guild in self.guilds:
            print(f"🔄 Clearing commands in guild: {guild.name} ({guild.id})")
            self.tree.clear_commands(guild=guild)
            await self.tree.sync(guild=guild)
            print(f"✅ Commands wiped for {guild.name}")

        print("💥 All commands wiped. Bot will exit in 5 seconds.")
        await asyncio.sleep(5)
        await self.close()  # shutdown bot cleanly

bot = WipeBot()
bot.run(TOKEN)
