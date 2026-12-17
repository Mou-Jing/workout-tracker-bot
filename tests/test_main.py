import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from bot.main import COMMANDS, WELCOME, register_commands


def test_welcome_lists_every_command():
    for command, _ in COMMANDS:
        assert f"/{command}" in WELCOME


def test_register_commands_sets_them_on_telegram():
    bot = SimpleNamespace(set_my_commands=AsyncMock())
    app = SimpleNamespace(bot=bot)
    asyncio.run(register_commands(app))
    (sent_commands,), _ = bot.set_my_commands.call_args
    assert [(c.command, c.description) for c in sent_commands] == COMMANDS
