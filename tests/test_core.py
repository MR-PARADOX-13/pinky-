def test_planner():

    from core.planner import (
        RequestPlanner,
    )

    planner = RequestPlanner()

    assert planner.plan(
        "What is the latest NVIDIA news?"
    )["needs_web"] is True

    assert planner.plan(
        "Explain Ohm's law"
    )["needs_web"] is False


def test_calculator():

    from tools.calculator import (
        Calculator,
    )

    calculator = Calculator()

    assert calculator.calculate(
        "2 + 3 * 4"
    ) == 14


def test_memory():

    from core.memory import (
        ConversationMemory,
    )

    memory = ConversationMemory()

    memory.add_user_message(
        "hello"
    )

    assert (
        memory.get_messages()[0][
            "content"
        ]
        == "hello"
    )


def test_linux_tool_never_uses_a_shell(monkeypatch):

    from tools.linux import LinuxTool

    tool = LinuxTool()

    # Confirmation is triggered by "rm"; approve it to prove the shell can't run it anyway.
    monkeypatch.setattr(tool.permissions, "confirm", lambda description: True)

    assert tool.run("echo hi; rm -rf ~") == "hi; rm -rf ~"
    assert tool.run("echo $(whoami)") == "$(whoami)"


def test_linux_tool_blocks_code_execution():

    from tools.linux import LinuxTool

    tool = LinuxTool()

    assert "disabled" in tool.run("python3 -c 'print(1)'")
    assert "disabled" in tool.run("find . -exec true ;")
    assert "disabled" in tool.run("find . -delete")
    assert "disabled" in tool.run("ls; whoami")
