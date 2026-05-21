from src.use_cases.geo_intake import parse_telegram_command


def test_parse_new_task_command_extracts_region():
    parsed = parse_telegram_command("/new_task Carrara")

    assert parsed.kind == "new_task"
    assert parsed.region_query == "Carrara"


def test_parse_plain_text_as_new_task_region():
    parsed = parse_telegram_command("Merrimac")

    assert parsed.kind == "new_task"
    assert parsed.region_query == "Merrimac"
    assert parsed.chunk_ids == []


def test_parse_region_with_manual_chunk_selection():
    parsed = parse_telegram_command("Labrador chunk 1 and 3")

    assert parsed.kind == "new_task"
    assert parsed.region_query == "Labrador"
    assert parsed.chunk_ids == [1, 3]
    assert parsed.selection_mode is None


def test_parse_chunk_selection_mode_whole_chunk():
    parsed = parse_telegram_command("Carrara chunk 2 whole chunk")

    assert parsed.kind == "new_task"
    assert parsed.region_query == "Carrara"
    assert parsed.chunk_ids == [2]
    assert parsed.selection_mode == "whole_chunk"


def test_parse_chunk_selection_mode_ai_fragment():
    parsed = parse_telegram_command("Carrara chunk 2 AI fragment 3")

    assert parsed.kind == "new_task"
    assert parsed.region_query == "Carrara"
    assert parsed.chunk_ids == [2]
    assert parsed.selection_mode == "ai_fragment"
    assert parsed.selected_fragment_index == 3


def test_parse_chunk_selection_mode_parcel_query():
    parsed = parse_telegram_command("Carrara chunk 2 parcel 12 Riverwalk Drive")

    assert parsed.kind == "new_task"
    assert parsed.region_query == "Carrara"
    assert parsed.chunk_ids == [2]
    assert parsed.selection_mode == "cadastral_parcel"
    assert parsed.selected_parcel_query == "12 Riverwalk Drive"


def test_parse_chunk_selection_mode_lot_plan_query():
    parsed = parse_telegram_command("Carrara chunk 2 lot/plan 1RP100001")

    assert parsed.kind == "new_task"
    assert parsed.region_query == "Carrara"
    assert parsed.chunk_ids == [2]
    assert parsed.selection_mode == "cadastral_parcel"
    assert parsed.selected_parcel_query == "1RP100001"


def test_parse_status_command():
    parsed = parse_telegram_command("/status")

    assert parsed.kind == "status"


def test_parse_unknown_slash_command_as_unsupported():
    parsed = parse_telegram_command("/unknown")

    assert parsed.kind == "unsupported"
