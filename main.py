import discord
from discord import app_commands, Embed, Poll
from discord.ui import View, Button 
import functools
import os
from dotenv import load_dotenv
import misc
import re
import time
import math
from datetime import timedelta
from random import choice

load_dotenv()
TEST_GUILD_ID = int(os.getenv("TEST_GUILD_ID")) 

class MyClient(discord.Client):
    def __init__(self, *, intents: discord.Intents):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        guild = discord.Object(id=TEST_GUILD_ID)
        synced = await self.tree.sync(guild=guild)
        print(f"synced {len(synced)} commands to {TEST_GUILD_ID}: {[c.name for c in synced]}")

    async def on_ready(self):
        print(f'logged in as {self.user}!')

intents = discord.Intents.default()
intents.message_content = True
client = MyClient(intents=intents)

def decorator(func):
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        interaction = args[0]
        print(f"received command '{func.__name__}' from {interaction.guild}, {interaction.channel}")
        result = await func(*args, **kwargs)
        return result
    return wrapper

class JoinView(View):
    def __init__(self, channel):
        super().__init__() 
        self.channel = channel

    @discord.ui.button(label="join game", style=discord.ButtonStyle.primary)
    async def click_me(self, interaction: discord.Interaction, button: Button):
        print(f"adding {interaction.user} to {self.channel}")
        members = misc.fetch_data(["games", self.channel[5:], "members"])
        misc.update_data(["games", self.channel[5:], "members"], members + [interaction.user.id])
        await interaction.response.send_message(f"you have been added to #{self.channel}!", ephemeral=True)
        await self.channel.set_permissions(interaction.user, view_channel=True, send_messages=True)

def rule_embed(game_id):
    game_data = misc.fetch_data(["games", game_id])
    allowed = [
        f"the syllables **{', '.join(game_data['syllables']['revealed'])}** (in both uppercase and lowercase)", 
        f"the emojis {''.join(game_data['emojis']['creation'] + game_data['emojis']['communication'])}",
        f":thumbsup::thumbsdown::white_check_mark::x: for yes/no",
        "markdown formatting (bold, italic, underline)",
        "other punctuation (,.?!:)"
    ]
    embed = Embed(
        title=f"rules: game-{game_id}",
        description="in this channel, you are only allowed to use:\n" + "\n".join(["- " + i for i in allowed])
    )
    return embed

@client.tree.command(name="play", description="make a new game!")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
@decorator
async def play(interaction: discord.Interaction):
    guild = interaction.guild
    if not guild:
        await interaction.response.send_message("sorry, this command can only be used in a server.")
    else:
        category_exists = any([i.name == "bobobot" for i in guild.categories])
        everyone = guild.default_role
        if category_exists:
            category = [i for i in guild.categories if i.name == "bobobot"][0]
        else:
            category = await guild.create_category(name="bobobot")
            await category.set_permissions(client.user, view_channel=True)
            await category.set_permissions(everyone, view_channel=False)
        game_id = misc.alphanumeric_string(check=lambda x: x not in misc.load_json()["games"])
        channel = await guild.create_text_channel("game-" + game_id, category=category)
        await channel.set_permissions(client.user, view_channel=True)
        await channel.set_permissions(interaction.user, view_channel=True)
        await channel.set_permissions(everyone, view_channel=False)

        syllables = misc.generate_syllables()
        emojis = [i.strip(chr(65039)) for i in misc.emoji_deck() if i] 
        misc.update_data(
            ["games", game_id], 
            {
                "guild": guild.id, 
                "channel": channel.id,
                "members": [interaction.user.id],
                "syllables": {
                    "revealed": syllables[:2],
                    "draw": syllables[2:]
                },
                "emojis": {
                    "creation": emojis[:13],
                    "communication": [],
                    "draw": emojis[13:]
                },
                "status": {
                    "stage": "creation",
                    "words": ["" for _ in range(13)],
                    "communication": {
                        "communicator": None,
                        "communicated": [],
                        "skipping": [],
                        "answer": "",
                        "phrase": "",
                        "lives": 2
                    }
                },
                "scoring": {}
            }
        )
        embed = rule_embed(game_id)
        await channel.send(embed=embed)

        await interaction.response.send_message(f"game-{game_id} has been created.", view=JoinView(channel))

@client.tree.command(name="close", description="close the game.")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def close(interaction: discord.Interaction):
    guild = interaction.guild
    if not guild:
        await interaction.response.send_message("sorry, this command can only be used in a server.")
    else:
        pattern = re.compile(r"^game-[a-z0-9]{10}$")
        if pattern.match(interaction.channel.name):
            game_id = interaction.channel.name[5:]

            status = misc.fetch_data(["games", game_id, "status"])
            if status["stage"] == "end" or (status["stage"] == "communication" and not status["communication"]["communicator"]):
                members = misc.fetch_data(["games", game_id, "members"])
                misc.update_data(["games", game_id, "status", "stage"], "end")
                for member in members:
                    user = await client.fetch_user(member)
                    await interaction.channel.set_permissions(user, view_channel=True, send_messages=False)
                await interaction.response.send_message(f"game-{game_id} has been closed.")
            else:
                await interaction.response.send_message(f"your game is not done yet!")
        else:
            await interaction.response.send_message("sorry, this command cannot be used here.")

@client.tree.command(name="rules", description="rules of the game")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def rules(interaction: discord.Interaction):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(interaction.channel.name):
        game_id = interaction.channel.name[5:]
        await interaction.response.send_message(embed=rule_embed(game_id))
    else:
        await interaction.response.send_message("sorry, this command cannot be used here.")

@client.tree.command(name="syllable", description="add a new syllable")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def syllable(interaction: discord.Interaction, num: int = 1):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(interaction.channel.name):
        game_id = interaction.channel.name[5:]
        stage = misc.fetch_data(["games", game_id, "status", "stage"])
        if stage == "creation":
            syllables = misc.fetch_data(["games", game_id, "syllables"])
            num = min(num, 5 - len(syllables["revealed"]))
            if num:
                misc.update_data(["games", game_id, "syllables", "revealed"], syllables["revealed"] + syllables["draw"][:num])
                misc.update_data(["games", game_id, "syllables", "draw"], syllables["draw"][num:])
                await interaction.response.send_message(f"new syllable(s) added: **{', '.join(syllables['draw'][:num])}**", embed=rule_embed(game_id))
            else:
                await interaction.response.send_message(f"no more syllables can be added!", embed=rule_embed(game_id))
        else:
            await interaction.response.send_message(f"this command can only be used in the creation stage.")
    else:
        await interaction.response.send_message("sorry, this command cannot be used here.")

def status_embed(game_id):
    game_data = misc.fetch_data(["games", game_id])
    embed = Embed(
        title=f"words: game-{game_id}"
    )
    embed.add_field(
        name="stage",
        value=game_data['status']['stage']
    )
    communicator = game_data["status"]["communication"]["communicator"]
    embed.add_field(
        name="communicator",
        value=f"<@{communicator}>" if communicator else "none"
    )
    phrase = game_data["status"]["communication"]["phrase"]
    embed.add_field(
        name="phrase",
        value=phrase if phrase else "none"
    )
    members = len(game_data["members"])
    remaining = members - len(game_data["status"]["communication"]["communicated"])
    embed.add_field(
        name="players",
        value=members
    )
    embed.add_field(
        name="pending communicators",
        value=remaining
    )
    lives = game_data["status"]["communication"]["lives"]
    embed.add_field(
        name="lives left",
        value=lives
    )
    embed.add_field(
        name="words and phrases:",
        value="\n".join(
            [f"{game_data['emojis']['creation'][i]}: {game_data['status']['words'][i]}" for i in range(13)]
        )
    )

    return embed

@client.tree.command(name="status", description="show all emojis and their assigned words")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def status(interaction: discord.Interaction):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(interaction.channel.name):
        game_id = interaction.channel.name[5:]
        await interaction.response.send_message(embed=status_embed(game_id))
    else:
        await interaction.response.send_message("sorry, this command cannot be used here.")

async def update_word(game_id, emoji, words, interaction=None, msg=None, content=""):
    emoji_list = list(misc.fetch_data(["games", game_id, "emojis", "creation"]))
    index = emoji_list.index(emoji)
    word_list = misc.fetch_data(["games", game_id, "status", "words"])
    word_list[index] = words
    misc.update_data(["games", game_id, "status", "words"], word_list)
    time.sleep(5)
    if interaction:
        await interaction.response.send_message(embed=status_embed(game_id))
    elif msg:
        await msg.reply(content, embed=status_embed(game_id))

@client.tree.command(name="set", description="assign words to an emoji")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def set_(interaction: discord.Interaction, emoji: str, words: str = ""):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(interaction.channel.name):
        game_id = interaction.channel.name[5:]
        stage = misc.fetch_data(["games", game_id, "status", "stage"])
        if stage == "creation":
            emoji_list = list(misc.fetch_data(["games", game_id, "emojis", "creation"]))
            if emoji in emoji_list and misc.validate_message(words, game_id):
                await update_word(game_id, emoji, words, interaction=interaction)
        else:
            await interaction.response.send_message(f"this command can only be used in the creation stage.")
    else:
        await interaction.response.send_message("sorry, this command cannot be used here.")

@client.tree.command(name="setpoll", description="assign words to an emoji through a poll")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
@app_commands.choices(
    win=[
        app_commands.Choice(name="supermajority", value="supermajority"),
        app_commands.Choice(name="majority", value="majority"),
        app_commands.Choice(name="most voted", value="most voted")
    ]
)
async def setpoll(interaction: discord.Interaction, emoji: str, options: str, win: str = "supermajority", duration: int = 30):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(interaction.channel.name):
        game_id = interaction.channel.name[5:]
        emoji_list = list(misc.fetch_data(["games", game_id, "emojis", "creation"]))
        options_list = list(set(options.split(","))) 
        binary = False
        if len(options_list) == 1:
            binary = True
            win = "majority"
            option = options_list[0]
            options_list = [f"✅ {option}", f"❌ {options}"]
        all_valid = all([misc.validate_message(i, game_id) for i in options_list])

        if emoji in emoji_list and all_valid:
            poll_obj = Poll(question=f"{emoji} - {misc.format_duration(duration)} ({win})", duration=timedelta(hours=24))
            for option in options_list:
                poll_obj = poll_obj.add_answer(text=option, emoji=emoji)
            await interaction.response.send_message(poll=poll_obj)
            msg = await interaction.original_response()
            time.sleep(duration)
            await msg.poll.end()
            answers = {answer.media.text: answer.vote_count for answer in msg.poll.answers}
            total_votes = sum(answers.values())
            max_votes = max(answers.values())
            winners = [i for i in answers if answers[i] == max_votes]
            if len(winners) > 1:
                await msg.reply("due to a tie, no updates were made.")
                return
            winner = winners[0]
            match win:
                case "supermajority":
                    req = math.ceil(total_votes * 2 / 3)
                    if max_votes < req:
                        await msg.reply(f"the winning option did not have enough votes (required: {req})")
                    else:
                        await update_word(game_id, emoji, winner, msg=msg, content=f"{emoji} has been updated to {winner}!")
                case "majority":
                    req = math.ceil(total_votes / 2)
                    if max_votes < req:
                        await msg.reply(f"the winning option did not have enough votes (required: {req})")
                    else:
                        if binary and winner.startswith("✅"):
                            await update_word(game_id, emoji, winner[2:], msg=msg, content=f"{emoji} has been updated to {winner[2:]}!")                            
                        elif binary:
                            await msg.reply(f"no changes made.")
                        else:
                            await update_word(game_id, emoji, winner, msg=msg, content=f"{emoji} has been updated to {winner}!")
                case "most voted":
                    await update_word(game_id, emoji, winner, msg=msg, content=f"{emoji} has been updated to {winner}!")
    else:
        await interaction.response.send_message("sorry, this command cannot be used here.")

class LockInView(View):
    def __init__(self, interaction):
        super().__init__() 
        self.interaction = interaction
        self.channel = interaction.channel
        self.clicks = []

    @discord.ui.button(label="i agree!", style=discord.ButtonStyle.primary)
    async def click_me(self, interaction: discord.Interaction, button: Button):
        game_id = self.channel.name[5:]
        members = misc.fetch_data(["games", game_id, "members"])
        self.clicks = [i for i in self.clicks + [interaction.user.id] if i in members]
        if len(self.clicks) == len(members):
            misc.update_data(["games", game_id, "status", "stage"], "communication")
            await interaction.message.edit(content="moving on to communication stage!", view=None)
        else:
            message = [
                "".join(f"<@{i}>" for i in members),
                f"to move on to the communication stage, all of the players must agree.",
                "if you have any inactive members, it might be a good idea to kick them temporarily.",
                f"number of players who have agreed so far: {len(self.clicks)}/{len(members)}", 
                "",
                "here are your current words:"
            ]
            await interaction.message.edit(content="\n".join(message))
        await interaction.response.send_message(f"received.", ephemeral=True)

@client.tree.command(name="lockin", description="lock in all of your words and move on to the communication stage.")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def lockin(interaction: discord.Interaction):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(interaction.channel.name):
        game_id = interaction.channel.name[5:]
        stage = misc.fetch_data(["games", game_id, "status", "stage"])
        if stage == "creation":
            words = misc.fetch_data(["games", game_id, "status", "words"])
            members = misc.fetch_data(["games", game_id, "members"])
            if all(words) and len(members) > 1:
                message = [
                    "".join(f"<@{i}>" for i in members),
                    f"to move on to the communication stage, all of the players must agree.",
                    "if you have any inactive members, it might be a good idea to kick them temporarily.",
                    f"number of players who have agreed so far: 0/{len(members)}",  
                    "",
                    "here are your current words:"
                ]
                await interaction.response.send_message("\n".join(message), view=LockInView(interaction), embed=status_embed(game_id))
            elif len(members) <= 1:
                await interaction.response.send_message("you need 2 or more players to move to the communication round.")
            elif not all(words):
                await interaction.response.send_message("you have not defined all emojis. please do so first!")
        else:
            await interaction.response.send_message(f"this command can only be used in the creation stage.")
    else:
        await interaction.response.send_message("sorry, this command cannot be used here.")

@client.tree.command(name="newround", description="start a new communication round!")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def newround(interaction: discord.Interaction):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(interaction.channel.name):
        game_id = interaction.channel.name[5:]
        stage = misc.fetch_data(["games", game_id, "status", "stage"])
        if stage == "communication":
            communicator = misc.fetch_data(["games", game_id, "status", "communication", "communicator"])
            if not communicator:
                draw_emojis = misc.fetch_data(["games", game_id, "emojis", "draw"])
                round_emojis = draw_emojis[:6]
                misc.update_data(["games", game_id, "emojis", "communication"], round_emojis)
                misc.update_data(["games", game_id, "emojis", "draw"], draw_emojis[6:])            

                members = misc.fetch_data(["games", game_id, "members"])
                communicated = misc.fetch_data(["games", game_id, "status", "communication", "communicated"])
                communicator = choice([member for member in members if member not in communicated])
                misc.update_data(["games", game_id, "status", "communication", "communicator"], communicator)

                user = await interaction.guild.fetch_member(communicator)

                embed = Embed(
                    title=f"{user.name}'s communication round",
                    description="emojis for this round: " + "".join(round_emojis) + "\nplease run `/choose` with your chosen emoji and phrase. the rest of the players will have to guess this emoji from the phrase you have given.\nalternatively, players can use `/skip` to skip this player. if more than half of the players vote, this player's round will be skipped."
                )
                await interaction.response.send_message(f"<@{communicator}>, it is your turn to be the communicator!", embed=embed)
            else:
                await interaction.response.send_message(f"there is already a communication round at the moment.")
        else:
            await interaction.response.send_message(f"this command can only be used in the communication stage.")
    else:
        await interaction.response.send_message("sorry, this command cannot be used here.")

@client.tree.command(name="choose", description="choose your emoji and phrase.")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def choose(interaction: discord.Interaction, emoji: str, phrase: str):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(interaction.channel.name):
        game_id = interaction.channel.name[5:]
        stage = misc.fetch_data(["games", game_id, "status", "stage"])
        if stage == "communication":
            communicator = misc.fetch_data(["games", game_id, "status", "communication", "communicator"])
            if interaction.user.id == communicator:
                round_emojis = misc.fetch_data(["games", game_id, "emojis", "communication"])
                answer = misc.fetch_data(["games", game_id, "status", "communication", "answer"])
                if not answer:
                    if emoji.strip(chr(65039)) in round_emojis:
                        misc.update_data(["games", game_id, "status", "communication", "answer"], emoji.strip(chr(65039)))
                        misc.update_data(["games", game_id, "status", "communication", "phrase"], phrase)

                        embed = Embed(
                            title=f"{interaction.user.name} has chosen!",
                            description=f"phrase: {phrase}\nemojis for this round: {''.join(round_emojis)}"
                        )
                        await interaction.response.send_message(f"thank you for choosing. you will be muted until your round is over.", ephemeral=True)
                        await interaction.channel.send(embed=embed)
                        await interaction.channel.set_permissions(interaction.user, send_messages=False, view_channel=True)
                    else:
                        await interaction.response.send_message(f"the emoji must be one of the following: " + "".join(round_emojis), ephemeral=True)
                else:
                    await interaction.response.send_message(f"there has already been an answer chosen.")
            else:
                await interaction.response.send_message(f"only the communicator can run this command.")
        else:
            await interaction.response.send_message(f"this command can only be used in the communication stage.")
    else:
        await interaction.response.send_message("sorry, this command cannot be used here.")

async def end_game(channel):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(channel.name):
        game_id = channel.name[5:]
        stage = misc.fetch_data(["games", game_id, "status", "stage"])
        if stage == "communication":
            embed = Embed(
                title=f"game-{game_id} has ended!",
                description="every communicator gets 10 XP, as well as up to another 10 XP on how well they communicated (i.e. how much of the other players voted correctly)."
            )
            scoring = misc.fetch_data(["games", game_id, "scoring"])
            profiles = misc.fetch_data(["profiles"])
            for player in scoring:
                if player not in profiles:
                    profiles[player] = {}
                profiles[player][game_id] = scoring[player]
                player_object = await channel.guild.fetch_member(player)
                embed.add_field(name=player_object.name, value=scoring[player])
            misc.update_data(["profiles"], profiles)
            await channel.send(embed=embed)
            members = misc.fetch_data(["games", game_id, "members"])
            for member in members:
                member_obj = await channel.guild.fetch_member(member)
                await channel.set_permissions(member_obj, send_messages=False, view_channel=True)

@client.tree.command(name="skip", description="skip the current communicator.")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def newround(interaction: discord.Interaction):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(interaction.channel.name):
        game_id = interaction.channel.name[5:]
        stage = misc.fetch_data(["games", game_id, "status", "stage"])
        if stage == "communication":
            communicator = misc.fetch_data(["games", game_id, "status", "communication", "communicator"])
            if communicator:
                skipping = misc.fetch_data(["games", game_id, "status", "communication", "skipping"])
                skipping.append(interaction.user.id)
                members = misc.fetch_data(["games", game_id, "members"])
                if len(skipping) >= len(members) / 2:
                    communicated = misc.fetch_data(["games", game_id, "status", "communication", "communicated"])
                    misc.update_data(["games", game_id, "status", "communication"], {
                        "communicator": None,
                        "communicated": communicated + [communicator],
                        "skipping": [],
                        "answer": "",
                        "phrase": ""
                    })
                    user = await interaction.guild.fetch_member(communicator)
                    await interaction.channel.set_permissions(user, send_messages=True, view_channel=True)
                    await interaction.response.send_message(f"{len(skipping)} people have voted to skip! this round is over. to start a new one, use `/newround`.")
                    if len(communicated) + 1 == len(members):
                        await end_game(interaction.channel)
                else:
                    misc.update_data(["games", game_id, "status", "communication", "skipping"], skipping)
                    await interaction.response.send_message(f"{len(skipping)} people have voted to skip! ({math.ceil(len(members) / 2)} votes required)")
            else:
                await interaction.response.send_message(f"this command can only be used when there is a communicator (i.e. you are in a communication round). to start a new one, use `/newround`.")
        else:
            await interaction.response.send_message(f"this command can only be used in the communication stage.")
    else:
        await interaction.response.send_message("sorry, this command cannot be used here.")

@client.tree.command(name="guesspoll", description="run a poll to decide on the final guess. if a winner is chosen, ends the round.")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def guesspoll(interaction: discord.Interaction, win: str = "supermajority", duration: int = 30):
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    if pattern.match(interaction.channel.name):
        game_id = interaction.channel.name[5:]
        stage = misc.fetch_data(["games", game_id, "status", "stage"])
        if stage == "communication":
            communicator = misc.fetch_data(["games", game_id, "status", "communication", "communicator"])
            if communicator:
                round_emojis = [i.strip(chr(65039)) for i in misc.fetch_data(["games", game_id, "emojis", "communication"])]
                phrase = misc.fetch_data(["games", game_id, "status", "communication", "phrase"])
                poll_obj = Poll(question=f"{phrase} - {misc.format_duration(duration)} ({win})", duration=timedelta(hours=24))
                for emoji in round_emojis:
                    poll_obj = poll_obj.add_answer(text=emoji, emoji=emoji)

                await interaction.response.send_message(poll=poll_obj)
                msg = await interaction.original_response()
                time.sleep(duration)
                await msg.poll.end()

                answers = {answer.media.text: answer.vote_count for answer in msg.poll.answers}
                total_votes = sum(answers.values())
                max_votes = max(answers.values())
                winners = [i for i in answers if answers[i] == max_votes]
                if len(winners) > 1:
                    await msg.reply("due to a tie, no updates were made.")
                    return
                winner = winners[0]
                answer = ""

                match win:
                    case "supermajority":
                        req = math.ceil(total_votes * 2 / 3)
                        if max_votes < req:
                            await msg.reply(f"the winning option did not have enough votes (required: {req})")
                        else:
                            answer = winner
                    case "majority":
                        req = math.ceil(total_votes / 2)
                        if max_votes < req:
                            await msg.reply(f"the winning option did not have enough votes (required: {req})")
                        else:
                            answer = winner
                    case "most voted":
                        answer = winner

                correct = misc.fetch_data(["games", game_id, "status", "communication", "answer"])
                lives = misc.fetch_data(["games", game_id, "status", "communication", "lives"])
                if answer == correct:
                    await interaction.followup.send("you guessed right! use `/newround` to start a new round.")
                else:
                    lives -= 1
                    misc.update_data(["games", game_id, "status", "communication", "lives"], lives - 1)
                    if lives == 1:
                        await interaction.followup.send(f"you guessed wrong! don't worry though, you still have one more life left! if you get one more wrong though, everyone loses.")
                    else:
                        await interaction.followup.send(f"you guessed wrong! unfortunately, that was your last life so everyone loses!")
                
                communicated = misc.fetch_data(["games", game_id, "status", "communication", "communicated"])
                misc.update_data(["games", game_id, "status", "communication"], {
                    "communicator": None,
                    "communicated": communicated + [communicator],
                    "skipping": [],
                    "answer": "",
                    "phrase": "",
                    "lives": lives
                })

                scoring = misc.fetch_data(["games", game_id, "scoring"])
                correct_guesses = answers[correct] 
                members = misc.fetch_data(["games", game_id, "members"])
                scoring[communicator] = 10 + round(correct_guesses / len(members) * 10) 
                misc.update_data(["games", game_id, "scoring"], scoring)

                user = await interaction.guild.fetch_member(communicator)
                await interaction.channel.set_permissions(user, send_messages=True, view_channel=True)

                if len(communicated) + 1 == len(members):
                    await end_game(interaction.channel)
            else:
                await interaction.response.send_message(f"this command can only be used when there is a communicator (i.e. you are in a communication round). to start a new one, use `/newround`.")
        else:
            await interaction.response.send_message(f"this command can only be used in the communication stage.")
    else:
        await interaction.response.send_message("sorry, this command cannot be used here.")

def leaderboard(server=None):
    games = misc.fetch_data(["games"])
    user_profiles = misc.fetch_data(["profiles"])
    scores = {}
    for user in user_profiles:
        scores[user] = 0
        for game in user_profiles[user]:
            if not server or games[game]["guild"] == server:
                scores[user] += user_profiles[user][game]
    
    scores = dict(sorted(scores.items(), key=lambda x: x[1], reverse=True))

    ranks = {}
    last = None
    count = 0
    potadd = 0
    for user in scores:
        tie = last and scores[last] == scores[user]
        if tie:
            potadd += 1
            ranks[int(last)]["tied"] = True
        else:
            count += potadd + 1
        ranks[int(user)] = {"rank": count, "tied": tie}
        last = user

    return ranks

@client.tree.command(name="profile", description="get profile of a user.")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def profile(interaction: discord.Interaction, user: discord.User = None):
    if not user:
        user = interaction.user
    user_profile = misc.fetch_data(["profiles", str(user.id)])
    games = misc.fetch_data(["games"])
    score = {"total": 0, "server": 0}
    for game in user_profile:
        score["total"] += user_profile[game]
        if games[game]["guild"] == interaction.guild_id:
            score["server"] += user_profile[game]

    embed = discord.Embed(title=f"{user.global_name} ({user.name})'s profile")

    global_ranking = leaderboard()[user.id]
    embed.add_field(name="global ranking", value=str(global_ranking["rank"]) + (" (tied)" if global_ranking["tied"] else ""))

    server_ranking = leaderboard(server=interaction.guild_id)[user.id]
    embed.add_field(name="server ranking", value=str(server_ranking["rank"]) + (" (tied)" if server_ranking["tied"] else ""))

    for i in score:
        embed.add_field(name=f"{i} score", value=score[i])
    embed.set_thumbnail(url=user.avatar.url)  # user's profile picture

    await interaction.response.send_message(embed=embed)

def ordinal(num):
    if (num % 100 >= 11 and num % 100 < 13) or num % 10 > 3 or not num % 10:
        return str(num) + "th"
    else:
        return str(num) + ["st", "nd", "rd"][num % 10 - 1]

async def leaderboard_embed(server=None, page=1):
    ls = leaderboard(server)
    if server:
        guild = client.get_guild(server)
        title = f"leaderboard for {guild.name}"
    else:
        title = f"global leaderboard"

    entries = list(ls.items())[page*10-10:page*10]
    body = ""
    for entry in entries:
        user = await client.fetch_user(entry[0])
        body += f"**" + ordinal(entry[1]["rank"]) + (" (tied)" if entry[1]["tied"] else "") + f"** - {user.name}\n"
    
    embed = discord.Embed(title=title, description=body)
    if server and guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    return embed

class LeaderboardView(View):
    def __init__(self, interaction, server):
        super().__init__()
        self.interaction = interaction
        self.server = server
        self.page = 1

    @discord.ui.button(label="⏪", style=discord.ButtonStyle.primary)
    async def start(self, interaction: discord.Interaction, button: Button):
        self.page = 1
        embed = await leaderboard_embed(self.server, self.page)
        await interaction.response.defer()
        await self.interaction.edit_original_response(embed=embed)

    @discord.ui.button(label="◀️", style=discord.ButtonStyle.primary)
    async def front(self, interaction: discord.Interaction, button: Button):
        self.page = max(self.page - 1, 1)
        embed = await leaderboard_embed(self.server, self.page)
        await interaction.response.defer()
        await self.interaction.edit_original_response(embed=embed)

    @discord.ui.button(label="▶️", style=discord.ButtonStyle.primary)
    async def back(self, interaction: discord.Interaction, button: Button):
        self.page = min(self.page + 1, math.ceil(len(leaderboard(self.server)) / 10))
        embed = await leaderboard_embed(self.server, self.page)
        await interaction.response.defer()
        await self.interaction.edit_original_response(embed=embed)

    @discord.ui.button(label="⏩", style=discord.ButtonStyle.primary)
    async def end(self, interaction: discord.Interaction, button: Button):
        self.page = max(math.ceil(len(leaderboard(self.server)) / 10), 1)
        embed = await leaderboard_embed(self.server, self.page)
        await interaction.response.defer()
        await self.interaction.edit_original_response(embed=embed)

@client.tree.command(name="leaderboard", description="shows a leaderboard.")
@app_commands.guilds(discord.Object(id=TEST_GUILD_ID))
@decorator
async def best(interaction: discord.Interaction, server: bool = False):
    server = interaction.guild_id if server else None
    embed = await leaderboard_embed(server=server)
    await interaction.response.send_message(embed=embed, view=LeaderboardView(interaction, server))

@client.event
async def on_message(message: discord.Message):
    if message.author == client.user:
        return
    pattern = re.compile(r"^game-[a-z0-9]{10}$")
    alphanumeric_name = pattern.match(message.channel.name)
    category = message.channel.category.name.lower() == "bobobot"
    if alphanumeric_name and category:
        game_id = message.channel.name[5:]
        stage = misc.fetch_data(["games", game_id, "status", "stage"])
        if stage != "end":
            if not misc.validate_message(message.content, game_id):
                print("invalid message!")
                await message.delete()
                print(f"{message.author}: {message.content}")

client.run(os.getenv("TOKEN"))
