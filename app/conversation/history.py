from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from app.database.models import Message


def build_history(messages: list[Message]) -> str:

    if not messages:
        return "No previous conversation."

    lines = []

    for message in messages:
        role = message.role.upper()

        lines.append(f"{role}: {message.content}")

    return "\n".join(lines)


def build_lc_messages(messages: list[Message]) -> list[BaseMessage]:
    """Convert stored rows to LangChain chat messages, oldest first."""

    lc_messages: list[BaseMessage] = []

    for message in messages:
        if message.role == "assistant":
            lc_messages.append(AIMessage(content=message.content))
        else:
            lc_messages.append(HumanMessage(content=message.content))

    return lc_messages
