from __future__ import annotations

import curses

from fish import Fish, collect_fish_types


def safe_addch(stdscr: curses.window, y: int, x: int, ch: object) -> None:
    try:
        stdscr.addch(y, x, ch)
    except curses.error:
        pass


def safe_addstr(stdscr: curses.window, y: int, x: int, text: str) -> None:
    try:
        stdscr.addstr(y, x, text)
    except curses.error:
        pass


def draw_popup_menu(
    stdscr: curses.window,
    fish_school: list[Fish],
    selected_index: int,
    menu_page: str,
) -> None:
    """Draw a centered popup with fish type list and details view."""
    height, width = stdscr.getmaxyx()
    fish_types = collect_fish_types(fish_school)

    if not fish_types:
        rows = ["No fish in tank"]
        title = "[ Fish ]"
        help_text = " Enter | m/ESC ="
        selected_row = selected_index
    elif menu_page == "detail":
        selected = fish_types[selected_index]
        title = "[ Fish Details ]"
        rows = [
            selected.art,
            f"Species: {selected.name}",
        ]
        if selected.catch_details:
            rows.append("")
            rows.append("Caught Fish:")
            for idx, detail in enumerate(selected.catch_details, start=1):
                label = detail.get("nickname", f"Catch {idx}")
                rows.append(f"- {label}")
                if "weight" in detail:
                    rows.append(f"  Weight: {detail['weight']}")
                if "length" in detail:
                    rows.append(f"  Length: {detail['length']}")
                if "location" in detail:
                    rows.append(f"  Location: {detail['location']}")
                if "description" in detail:
                    rows.append(f"  Note: {detail['description']}")
                rows.append("")

        rows.append("Tank Stats:")
        rows.append(f"Count: {selected.count}")
        rows.append(f"Speed: {selected.speed:.2f}")
        rows.append(f"Depth: {selected.favorite_depth:.2f}")
        help_text = " b back | m/ESC ="
        selected_row = selected_index
    else:
        title = "[ Fish ]"
        rows = [""]
        for idx, fish_type in enumerate(fish_types):
            prefix = ">" if idx == selected_index else " "
            rows.append(f"{prefix} {fish_type.art}")
        help_text = " Enter | m/ESC ="
        selected_row = selected_index + 1

    max_content = max(len(title), len(help_text), *(len(row) for row in rows))
    box_width = min(width - 4, max(28, max_content + 4))
    visible_rows = min(len(rows), max(1, height - 8))
    box_height = visible_rows + 4

    box_top = max(1, (height - box_height) // 2)
    box_left = max(2, (width - box_width) // 2)
    box_bottom = min(height - 2, box_top + box_height - 1)
    box_right = min(width - 3, box_left + box_width - 1)

    for y in range(box_top, box_bottom + 1):
        for x in range(box_left, box_right + 1):
            safe_addch(stdscr, y, x, " ")

    for x in range(box_left + 1, box_right):
        safe_addch(stdscr, box_top, x, "=")
        safe_addch(stdscr, box_bottom, x, "=")

    for y in range(box_top + 1, box_bottom):
        safe_addch(stdscr, y, box_left, "|")
        safe_addch(stdscr, y, box_right, "|")

    safe_addch(stdscr, box_top, box_left, "+")
    safe_addch(stdscr, box_top, box_right, "+")
    safe_addch(stdscr, box_bottom, box_left, "+")
    safe_addch(stdscr, box_bottom, box_right, "+")

    safe_addstr(stdscr, box_top, box_left + 2, title[: max(0, box_width - 4)])

    row_start = box_top + 1
    max_row_text = max(0, box_width - 4)
    start_idx = 0
    if len(rows) > visible_rows and selected_row >= visible_rows:
        start_idx = selected_row - visible_rows + 1

    for idx in range(visible_rows):
        row_idx = start_idx + idx
        if row_idx >= len(rows):
            break
        text_x = box_left + 2
        if menu_page == "detail" and row_idx == 0:
            text_x = max(box_left + 2, box_left + (box_width - len(rows[row_idx])) // 2)
        safe_addstr(stdscr, row_start + idx, text_x, rows[row_idx][:max_row_text])

    safe_addstr(
        stdscr,
        box_bottom,
        max(box_left + 2, box_right - len(help_text) - 1),
        help_text[: max(0, box_width - 4)],
    )
