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
