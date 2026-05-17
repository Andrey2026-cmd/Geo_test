from src.use_cases.geo_intake import parse_telegram_command


def test_parse_new_task_command_extracts_region():
    parsed = parse_telegram_command("/new_task Carrara")

    assert parsed.kind == "new_task"
    assert parsed.region_query == "Carrara"


def test_parse_plain_text_as_new_task_region():
    parsed = parse_telegram_command("Merrimac")

    assert parsed.kind == "new_task"
    assert parsed.region_query == "Merrimac"


def test_parse_status_command():
    parsed = parse_telegram_command("/status")

    assert parsed.kind == "status"


def test_parse_unknown_slash_command_as_unsupported():
    parsed = parse_telegram_command("/unknown")

    assert parsed.kind == "unsupported"
