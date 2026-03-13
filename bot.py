import discord
from discord.ext import commands
import json
import os

TOKEN = os.getenv("TOKEN")

VERIFICATION_CHANNEL_ID = 1481781301462696080
LOG_CHANNEL_ID = 1481781394983223446

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ---------------- DATABASE ---------------- #

try:
    with open("raids.json", "r") as f:
        raid_data = json.load(f)
except:
    raid_data = {}

def save_data():
    with open("raids.json", "w") as f:
        json.dump(raid_data, f)

# ---------------- VERIFY VIEW ---------------- #

class VerifyView(discord.ui.View):

    def __init__(self, user_id, raid_message):
        super().__init__(timeout=None)
        self.user_id = user_id
        self.raid_message = raid_message
        self.processed = False

    @discord.ui.button(label="Approve Raid", style=discord.ButtonStyle.green)
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):

        role = discord.utils.get(interaction.guild.roles, name="Raid Leader")

        if role not in interaction.user.roles:
            await interaction.response.send_message("Only Raid Leaders can approve.", ephemeral=True)
            return

        if self.processed:
            await interaction.response.send_message("This verification was already processed.", ephemeral=True)
            return

        self.processed = True

        user = interaction.guild.get_member(self.user_id)

        if not user:
            return

        # FIX: fetch latest raid message
        raid_channel = self.raid_message.channel
        message = await raid_channel.fetch_message(self.raid_message.id)

        embed = message.embeds[0]

        players_field = embed.fields[0].value

        if players_field == "No raiders yet":
            players = []
        else:
            players = players_field.split("\n")

        user_line = f"• {user.display_name}"

        if user_line in players:
            await interaction.response.send_message("Player already added.", ephemeral=True)
            return

        players.append(user_line)

        user_id = str(user.id)

        if user_id not in raid_data:
            raid_data[user_id] = 0

        raid_data[user_id] += 1
        save_data()

        raids = raid_data[user_id]

        if raids >= 20:
            role = discord.utils.get(interaction.guild.roles, name="Raid Leader")
            if role and role not in user.roles:
                await user.add_roles(role)

        desc = embed.description
        enemy = desc.split("\n")[0]

        new_embed = discord.Embed(
            title="⚔ Raid Started!",
            description=f"{enemy}\nRaiders Joined: *{len(players)}*",
            color=discord.Color.red()
        )

        new_embed.add_field(
            name="Players",
            value="\n".join(players),
            inline=False
        )

        await message.edit(embed=new_embed)

        log_channel = bot.get_channel(LOG_CHANNEL_ID)

        if log_channel:
            await log_channel.send(
                f"✅ Raid verified\nPlayer: {user.mention}\nEnemy: {enemy}\nTotal raids: {raids}"
            )

        # disable buttons
        for item in self.children:
            item.disabled = True

        await interaction.message.edit(view=self)

        await interaction.response.send_message(
            f"Raid approved for {user.mention}",
            ephemeral=True
        )

    @discord.ui.button(label="Deny Raid", style=discord.ButtonStyle.red)
    async def deny(self, interaction: discord.Interaction, button: discord.ui.Button):

        role = discord.utils.get(interaction.guild.roles, name="Raid Leader")

        if role not in interaction.user.roles:
            await interaction.response.send_message("Only Raid Leaders can deny.", ephemeral=True)
            return

        if self.processed:
            await interaction.response.send_message("This verification was already processed.", ephemeral=True)
            return

        self.processed = True

        for item in self.children:
            item.disabled = True

        await interaction.message.edit(view=self)

        await interaction.response.send_message("Raid denied.", ephemeral=True)

# ---------------- PROOF MODAL ---------------- #

class ProofModal(discord.ui.Modal, title="Raid Proof"):

    proof = discord.ui.TextInput(
        label="Screenshot Proof Link",
        placeholder="Paste screenshot link",
        required=True
    )

    def __init__(self, user_id, raid_message):
        super().__init__()
        self.user_id = user_id
        self.raid_message = raid_message

    async def on_submit(self, interaction: discord.Interaction):

        channel = bot.get_channel(VERIFICATION_CHANNEL_ID)

        embed = discord.Embed(
            title="Raid Verification Request",
            description=f"Player: {interaction.user.mention}",
            color=discord.Color.orange()
        )

        embed.add_field(name="Proof", value=self.proof.value, inline=False)

        view = VerifyView(self.user_id, self.raid_message)

        await channel.send(embed=embed, view=view)

        await interaction.response.send_message(
            "Proof submitted. Waiting for Raid Leader verification.",
            ephemeral=True
        )

# ---------------- ENEMY MODAL ---------------- #

class EnemyModal(discord.ui.Modal, title="Set Raid Enemy"):

    enemy = discord.ui.TextInput(
        label="Enemy Name",
        placeholder="Enter enemy clan",
        required=True
    )

    async def on_submit(self, interaction: discord.Interaction):

        message = interaction.message
        embed = message.embeds[0]

        desc = embed.description

        if "Raiders Joined" in desc:
            count = desc.split("*")[1]
        else:
            count = "0"

        new_embed = discord.Embed(
            title="⚔ Raid Started!",
            description=f"Enemy: **{self.enemy.value}**\nRaiders Joined: *{count}*",
            color=discord.Color.red()
        )

        if embed.fields:
            new_embed.add_field(
                name=embed.fields[0].name,
                value=embed.fields[0].value,
                inline=False
            )

        await interaction.response.edit_message(embed=new_embed)

# ---------------- RAID VIEW ---------------- #

class RaidView(discord.ui.View):

    @discord.ui.button(label="Join Raid", style=discord.ButtonStyle.green)
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):

        await interaction.response.send_modal(
            ProofModal(interaction.user.id, interaction.message)
        )

    @discord.ui.button(label="Set Enemy", style=discord.ButtonStyle.blurple)
    async def enemy(self, interaction: discord.Interaction, button: discord.ui.Button):

        role = discord.utils.get(interaction.guild.roles, name="Raid Leader")

        if role not in interaction.user.roles:
            await interaction.response.send_message(
                "Only Raid Leaders can set enemy.",
                ephemeral=True
            )
            return

        await interaction.response.send_modal(EnemyModal())

# ---------------- COMMANDS ---------------- #

@bot.command()
@commands.has_role("Raid Leader")
async def raid(ctx):

    view = RaidView()

    embed = discord.Embed(
        title="⚔ Raid Started!",
        description="Enemy: **Unknown**\nRaiders Joined: *0*",
        color=discord.Color.red()
    )

    embed.add_field(name="Players", value="No raiders yet", inline=False)

    await ctx.send(embed=embed, view=view)

@bot.command()
async def raids(ctx, member: discord.Member=None):

    member = member or ctx.author
    raids = raid_data.get(str(member.id), 0)

    await ctx.send(f"{member.display_name} has completed **{raids} raids**.")

@bot.command()
async def raidlb(ctx):

    if not raid_data:
        await ctx.send("No raids recorded yet.")
        return

    sorted_raids = sorted(raid_data.items(), key=lambda x: x[1], reverse=True)

    leaderboard = ""

    for i,(uid,raids) in enumerate(sorted_raids[:10],start=1):

        member = ctx.guild.get_member(int(uid))
        name = member.display_name if member else f"User {uid}"

        leaderboard += f"{i}. {name} — {raids} raids\n"

    embed = discord.Embed(
        title="🏆 Raid Leaderboard",
        description=leaderboard,
        color=discord.Color.gold()
    )

    await ctx.send(embed=embed)

@bot.command()
@commands.has_role("Raid Leader")
async def endraid(ctx):

    async for message in ctx.channel.history(limit=20):

        if message.author == bot.user and message.components:

            view = discord.ui.View()

            button = discord.ui.Button(
                label="Raid Ended",
                disabled=True,
                style=discord.ButtonStyle.red
            )

            view.add_item(button)

            embed = message.embeds[0]

            new_embed = discord.Embed(
                title="⚔ Raid Ended",
                description=embed.description,
                color=discord.Color.dark_red()
            )

            if embed.fields:
                new_embed.add_field(
                    name=embed.fields[0].name,
                    value=embed.fields[0].value,
                    inline=False
                )

            await message.edit(embed=new_embed, view=view)

            await ctx.send("Raid ended.")
            return

    await ctx.send("No active raid found.")

bot.run(TOKEN)