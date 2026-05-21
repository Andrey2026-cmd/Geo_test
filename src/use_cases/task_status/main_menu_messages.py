"""Persistent Telegram main menu messages for Geo-AI workflows."""
from __future__ import annotations

from src.domain.jobs import ProcessingJob

MAIN_MENU_REGION_RU = "Район"
MAIN_MENU_CHUNK_RU = "Чанк"
MAIN_MENU_FRAGMENT_RU = "Фрагмент"
MAIN_MENU_CADASTRAL_RU = "Кадастровый"
MAIN_MENU_BACK_RU = "Возврат"

MAIN_MENU_REGION_EN = "Region"
MAIN_MENU_CHUNK_EN = "Chunk"
MAIN_MENU_FRAGMENT_EN = "Fragment"
MAIN_MENU_CADASTRAL_EN = "Cadastral"
MAIN_MENU_BACK_EN = "Back"


def build_main_menu_keyboard(*, language: str = "ru") -> dict[str, object]:
    """Return the persistent high-level Telegram workflow keyboard."""
    if _is_english(language):
        rows = [
            [{"text": MAIN_MENU_REGION_EN}, {"text": MAIN_MENU_CHUNK_EN}],
            [{"text": MAIN_MENU_FRAGMENT_EN}, {"text": MAIN_MENU_CADASTRAL_EN}],
            [{"text": MAIN_MENU_BACK_EN}],
        ]
    else:
        rows = [
            [{"text": MAIN_MENU_REGION_RU}, {"text": MAIN_MENU_CHUNK_RU}],
            [{"text": MAIN_MENU_FRAGMENT_RU}, {"text": MAIN_MENU_CADASTRAL_RU}],
            [{"text": MAIN_MENU_BACK_RU}],
        ]
    return {"keyboard": rows, "resize_keyboard": True, "one_time_keyboard": False}


def build_main_menu_message(*, language: str = "ru") -> str:
    """Return the main menu prompt shown on /start and Back."""
    if _is_english(language):
        return "Choose what you want to check."
    return "Выберите, что нужно проверить."


def build_menu_input_prompt(*, menu_action: str, language: str = "ru") -> str:
    """Return the prompt for the selected high-level workflow."""
    action = normalize_main_menu_action(menu_action)
    if _is_english(language):
        prompts = {
            "region": "Enter a Queensland suburb, for example: Carrara.",
            "chunk": "Enter a suburb and chunk, for example: Carrara chunk 2. If the suburb has no chunk map yet, I will prepare it first.",
            "fragment": "Enter suburb, chunk and fragment, for example: Carrara chunk 2 fragment 5.",
            "cadastral": "Enter a lot/plan or address. You can also include suburb and chunk if you already know them.",
        }
    else:
        prompts = {
            "region": "Введите район Queensland, например: Carrara или Labrador.",
            "chunk": "Введите район и chunk, например: Carrara chunk 2. Если район ещё не разбит на chunk-и, я сначала подготовлю карту района.",
            "fragment": "Введите район, chunk и фрагмент, например: Carrara chunk 2 fragment 5.",
            "cadastral": "Введите lot/plan или адрес. Если знаете район и chunk, можно указать их вместе с запросом.",
        }
    return prompts.get(action, build_main_menu_message(language=language))


def build_back_to_main_menu_message(job: ProcessingJob | None = None, *, language: str = "ru") -> str:
    """Return a short message after abandoning the current incomplete workflow."""
    if _is_english(language):
        return "Returned to the main menu."
    return "Вернулся в главное меню."


def normalize_main_menu_action(raw_text: str) -> str | None:
    """Normalize Telegram main-menu button text into a workflow action."""
    normalized = " ".join(str(raw_text or "").strip().split()).lower()
    mapping = {
        MAIN_MENU_REGION_RU.lower(): "region",
        MAIN_MENU_CHUNK_RU.lower(): "chunk",
        MAIN_MENU_FRAGMENT_RU.lower(): "fragment",
        MAIN_MENU_CADASTRAL_RU.lower(): "cadastral",
        "кадастровый адрес": "cadastral",
        MAIN_MENU_BACK_RU.lower(): "back",
        MAIN_MENU_REGION_EN.lower(): "region",
        MAIN_MENU_CHUNK_EN.lower(): "chunk",
        MAIN_MENU_FRAGMENT_EN.lower(): "fragment",
        MAIN_MENU_CADASTRAL_EN.lower(): "cadastral",
        MAIN_MENU_BACK_EN.lower(): "back",
    }
    return mapping.get(normalized)


def _is_english(language: str | None) -> bool:
    return str(language or "ru").strip().lower() == "en"
