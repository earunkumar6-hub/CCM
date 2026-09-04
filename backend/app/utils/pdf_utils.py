import re
from typing import Any

import fitz  # PyMuPDF

from app.utils.formatting_utils import format_currency_value, format_date_value

# {{cond:VARIABLE_NAME}} - a conditional block, not a plain data placeholder. Its
# value comes from evaluating business-rule conditions against VARIABLE_NAME (a
# rule's action.targetField must equal it exactly), not from a dataset column.
# Listed separately (not folded into the generic {{FIELD}} pattern below) so
# extract_pdf_content can flag these and the field-mapping step can auto-resolve
# them instead of sending them to GPT-4/similarity matching against the dataset.
COND_BLOCK_PATTERN = re.compile(r"\{\{\s*cond:\s*([A-Za-z0-9_]+)\s*\}\}")

PLACEHOLDER_PATTERNS = [
    COND_BLOCK_PATTERN,
    re.compile(r"\{\{\s*([A-Za-z0-9_ .]+?)\s*\}\}"),   # {{FIELD}}
    # {FIELD} / {collection.field} - lookarounds keep this from also matching
    # the inner "{FIELD}" of a {{FIELD}} token above (which would double-count it).
    re.compile(r"(?<!\{)\{(?!\{)\s*([A-Za-z0-9_ .]+?)\s*(?<!\})\}(?!\})"),
    re.compile(r"<\s*([A-Za-z0-9_ .]+?)\s*>"),          # <FIELD>
    re.compile(r"\[\s*([A-Za-z0-9_ .]+?)\s*\]"),        # [FIELD]
    re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)"),           # $FIELD
]

PAPER_SIZES_PT = {
    "A4": (595.0, 842.0),
    "A3": (842.0, 1191.0),
    "Letter": (612.0, 792.0),
}

# Pagination is always computed at render time (it depends on how many pages the
# *composed* document ends up with, which the source data can never know in
# advance) - never sourced from the dataset. These are the placeholder names
# recognized as asking for it, matched case/spacing-insensitively.
PAGE_NUMBER_ALIASES = {"page_number", "pagenumber", "page_no", "pageno"}
PAGE_COUNT_ALIASES = {"page_count", "pagecount", "total_pages", "totalpages", "page_total", "pagetotal"}


def _normalize_key(key: str) -> str:
    return re.sub(r"[\s.]+", "_", key.strip().lower())


def is_page_number_field(extracted_format: str) -> bool:
    return _normalize_key(extracted_format) in PAGE_NUMBER_ALIASES


def is_page_count_field(extracted_format: str) -> bool:
    return _normalize_key(extracted_format) in PAGE_COUNT_ALIASES


def count_pages(pdf_bytes: bytes) -> int:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        return doc.page_count
    finally:
        doc.close()


def _classify_section(y: float, page_height: float) -> str:
    if y < page_height * 0.15:
        return "header"
    if y > page_height * 0.85:
        return "footer"
    return "body"


def _closest_paper_size(width: float, height: float) -> tuple[str, str]:
    orientation = "portrait" if height >= width else "landscape"
    w, h = (min(width, height), max(width, height))
    best_name, best_diff = "Custom", float("inf")
    for name, (pw, ph) in PAPER_SIZES_PT.items():
        diff = abs(pw - w) + abs(ph - h)
        if diff < best_diff:
            best_diff, best_name = diff, name
    if best_diff > 40:
        best_name = "Custom"
    return best_name, orientation


def extract_pdf_content(pdf_bytes: bytes) -> dict[str, Any]:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        page_count = doc.page_count
        first_page = doc[0]
        paper_size, orientation = _closest_paper_size(first_page.rect.width, first_page.rect.height)

        placeholders: list[dict[str, Any]] = []
        static_sections: list[dict[str, Any]] = []
        font_sizes: list[float] = []
        placeholder_counter = 0
        # Every non-empty span's full box/text, placeholder or not - used below to work
        # out whether a placeholder is the only thing on its line (nothing static or
        # another placeholder to its left), and to find the static label immediately to
        # a placeholder's left (e.g. "PREVIOUS BALANCE:" beside "{previous_balance}") so
        # a trailing block (see _detect_trailing_blocks) can carry its label along when
        # repositioned at composition time. A full-page-scope list, not just
        # header/footer, since that's the only way to tell a bare address line apart
        # from a labeled field sharing a row with static label text.
        all_spans: list[dict[str, Any]] = []
        # How many times we've already positioned this exact literal text on this
        # page, so that e.g. "Page {page_number} of {page_count}" - two distinct
        # tokens that can land in the SAME text span, hence the SAME span-level bbox
        # - each get their own precise, non-overlapping rect via search_for below
        # rather than sharing one coarse position.
        consumed_rects: dict[tuple[int, str], int] = {}

        for page_index in range(page_count):
            page = doc[page_index]
            page_height = page.rect.height
            blocks = page.get_text("dict")["blocks"]

            for block in blocks:
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "")
                        if not text.strip():
                            continue
                        font_sizes.append(span.get("size", 10.0))
                        bbox = span.get("bbox", [0, 0, 0, 0])
                        all_spans.append({
                            "page": page_index + 1,
                            "x0": float(bbox[0]), "y0": float(bbox[1]),
                            "x1": float(bbox[2]), "y1": float(bbox[3]),
                            "size": float(span.get("size", 10.0)),
                            "text": text.strip(),
                        })
                        found_any = False
                        for pattern in PLACEHOLDER_PATTERNS:
                            for match in pattern.finditer(text):
                                placeholder_counter += 1
                                found_any = True
                                extracted_format = match.group(1).strip()
                                is_conditional = pattern is COND_BLOCK_PATTERN

                                literal = match.group(0)
                                occurrence_index = consumed_rects.get((page_index, literal), 0)
                                consumed_rects[(page_index, literal)] = occurrence_index + 1
                                precise_rects = page.search_for(literal)
                                if occurrence_index < len(precise_rects):
                                    prect = precise_rects[occurrence_index]
                                    pos_x, pos_y, pos_w = prect.x0, prect.y0, prect.x1 - prect.x0
                                else:
                                    pos_x, pos_y, pos_w = bbox[0], bbox[1], bbox[2] - bbox[0]

                                placeholders.append({
                                    "placeholderId": f"p{placeholder_counter:03d}",
                                    "placeholderText": match.group(0),
                                    "extractedFormat": extracted_format,
                                    "pageNumber": page_index + 1,
                                    "position": {"x": float(pos_x), "y": float(pos_y)},
                                    "estimatedWidth": float(pos_w),
                                    "confidenceScore": 0.9,
                                    "section": _classify_section(bbox[1], page_height),
                                    "isConditional": is_conditional,
                                    # "collection.field" syntax (e.g. {transactions.date}) marks a
                                    # single prototype row that repeats once per item in the
                                    # record's "collection" array - not a flat data column.
                                    "isRepeating": "." in extracted_format and not is_conditional,
                                    "isPagination": not is_conditional and (
                                        is_page_number_field(extracted_format) or is_page_count_field(extracted_format)
                                    ),
                                    "fontSize": float(span.get("size", 10.0)),
                                })
                        if not found_any and len(text.strip()) > 2:
                            section = _classify_section(bbox[1], page_height)
                            if section in ("header", "footer"):
                                static_sections.append({
                                    "sectionType": section,
                                    "pageRange": [page_index + 1, page_index + 1],
                                    "text": text.strip(),
                                    "position": {"x": float(bbox[0]), "y": float(bbox[1])},
                                })

        # A placeholder is "standalone" (occupies a full line on its own, e.g. a bare
        # address line) if nothing else on the page - static text or another
        # placeholder - sits at roughly the same height and to its left. Fields that
        # share a row with a static label (e.g. "POLICY NUMBER:") aren't standalone.
        for p in placeholders:
            px, py, page_num = p["position"]["x"], p["position"]["y"], p["pageNumber"]
            same_line = [
                sp for sp in all_spans
                if sp["page"] == page_num and abs(sp["y0"] - py) <= 3
            ]
            p["isStandaloneLine"] = not any(sp["x0"] < px - 1 for sp in same_line)
            # The nearest static text ending at/before this placeholder on the same
            # line (e.g. "PREVIOUS BALANCE:" beside "{previous_balance}") - carried
            # along so a trailing block can bring its label when repositioned.
            label_candidates = [sp for sp in same_line if sp["x1"] <= px + 1 and sp["text"]]
            if label_candidates:
                label = max(label_candidates, key=lambda sp: sp["x1"])
                p["rowLabelText"] = label["text"]
                p["rowLabelBox"] = {"x0": label["x0"], "y0": label["y0"], "x1": label["x1"], "y1": label["y1"]}
                p["rowLabelFontSize"] = label["size"]

        repeating_blocks = _detect_repeating_blocks(placeholders) + _detect_dotted_repeating_rows(placeholders)
        collapsible_stacks = _detect_collapsible_stacks(placeholders)
        trailing_blocks = _detect_trailing_blocks(placeholders)

        avg_font_size = round(sum(font_sizes) / len(font_sizes)) if font_sizes else 10
        avg_font_size = min(max(avg_font_size, 8), 14)

        return {
            "pdfMetadata": {
                "pageCount": page_count,
                "paperSize": paper_size,
                "orientation": orientation,
                "fontSize": avg_font_size,
                "fontFamily": "Helvetica",
            },
            "extractedContent": {
                "staticSections": static_sections[:50],
                "placeholders": placeholders,
                "repeatingBlockRegions": repeating_blocks,
                "collapsibleStacks": collapsible_stacks,
                "trailingBlocks": trailing_blocks,
            },
        }
    finally:
        doc.close()


def _detect_repeating_blocks(placeholders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group placeholders that repeat at similar x-positions across multiple y rows
    on the same page into a single repeating block/table region."""
    by_page: dict[int, list[dict[str, Any]]] = {}
    for p in placeholders:
        by_page.setdefault(p["pageNumber"], []).append(p)

    blocks = []
    block_counter = 0
    for page_num, items in by_page.items():
        rows: dict[float, list[dict[str, Any]]] = {}
        for item in items:
            y_key = round(item["position"]["y"] / 5) * 5
            rows.setdefault(y_key, []).append(item)
        row_signatures: dict[str, list[float]] = {}
        for y_key, row_items in rows.items():
            # Strip digits so a row's "shape" (which fields it holds) is compared
            # independent of the row index baked into names like "Txn1_Amt" / "Txn2_Amt" -
            # otherwise every row looks unique and no repeat is ever detected, while
            # unrelated single-field rows that happen to share a text prefix (e.g.
            # "Cust_ID" and "Cust_Name" both starting with "Cust") falsely match instead.
            normalized = [re.sub(r"\d+", "", item["extractedFormat"]).strip("_") for item in row_items]
            sig = "|".join(sorted(normalized))
            row_signatures.setdefault(sig, []).append(y_key)

        for sig, y_keys in row_signatures.items():
            if len(y_keys) >= 2 and sig:
                block_counter += 1
                xs = [it["position"]["x"] for y in y_keys for it in rows[y]]
                blocks.append({
                    "blockId": f"block_{block_counter:03d}",
                    "blockType": "transaction_table",
                    "pageRange": [page_num, page_num],
                    "boundingBox": {
                        "top": min(y_keys),
                        "left": min(xs) if xs else 0.0,
                        "width": (max(xs) - min(xs)) if xs else 0.0,
                        "height": (max(y_keys) - min(y_keys)) if y_keys else 0.0,
                    },
                    "isSpreadAcrossPages": False,
                })
    return blocks


def _detect_dotted_repeating_rows(placeholders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group {collection.field} placeholders sharing a collection name and page into
    a single repeating-row prototype - the template holds one instance of the row,
    and composition inserts one copy per item in record[collection] (see
    append_repeating_rows below)."""
    groups: dict[tuple[int, str], list[dict[str, Any]]] = {}
    for p in placeholders:
        if not p.get("isRepeating"):
            continue
        collection = p["extractedFormat"].split(".", 1)[0]
        groups.setdefault((p["pageNumber"], collection), []).append(p)

    blocks = []
    block_counter = 0
    for (page_num, collection), items in groups.items():
        block_counter += 1
        xs = [it["position"]["x"] for it in items]
        ys = [it["position"]["y"] for it in items]
        blocks.append({
            "blockId": f"repeat_{block_counter:03d}",
            "blockType": "repeating_row_prototype",
            "pageRange": [page_num, page_num],
            "boundingBox": {
                "top": min(ys) if ys else 0.0,
                "left": min(xs) if xs else 0.0,
                "width": (max(xs) - min(xs)) if xs else 0.0,
                "height": 0.0,
            },
            "isSpreadAcrossPages": False,
            "groupingField": collection,
            "placeholderIds": [it["placeholderId"] for it in items],
        })
    return blocks


def _detect_collapsible_stacks(placeholders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group standalone-line placeholders (bare lines like a customer address block)
    that sit at the same x and increase in y at a roughly consistent step into a
    "stack" - composition can then compact it, skipping empty optional lines instead
    of leaving a gap (see apply_collapsible_stacks below)."""
    eligible = [
        p for p in placeholders
        if p.get("isStandaloneLine") and not p.get("isConditional")
        and not p.get("isRepeating") and not p.get("isPagination")
    ]
    groups: dict[tuple[int, float], list[dict[str, Any]]] = {}
    for p in eligible:
        x_key = round(p["position"]["x"] / 3) * 3
        groups.setdefault((p["pageNumber"], x_key), []).append(p)

    stacks = []
    stack_counter = 0
    for (page_num, _x_key), items in groups.items():
        if len(items) < 2:
            continue
        items = sorted(items, key=lambda it: it["position"]["y"])
        ys = [it["position"]["y"] for it in items]
        deltas = sorted(ys[i + 1] - ys[i] for i in range(len(ys) - 1))
        row_height = deltas[len(deltas) // 2] if deltas else 14.0
        stack_counter += 1
        stacks.append({
            "stackId": f"stack_{stack_counter:03d}",
            "pageNumber": page_num,
            "x": items[0]["position"]["x"],
            "topY": ys[0],
            "rowHeight": row_height,
            "placeholderIds": [it["placeholderId"] for it in items],
        })
    return stacks


def _detect_trailing_blocks(placeholders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Find the static summary fields that sit below a repeating row's prototype on
    the same page (e.g. a balance-summary box below a transaction table). These are
    currently pinned to the template's fixed coordinates, which only fits the
    transaction table's *example* row count - with more rows (or fewer) it either
    overlaps the table or leaves a large gap. append_repeating_rows repositions this
    block immediately after the table's real last row instead, using the relative
    spacing captured here (each item's baseline offset from the block's first item)
    so the block's own internal layout is preserved."""
    repeat_groups: dict[tuple[int, str], list[dict[str, Any]]] = {}
    for p in placeholders:
        if p.get("isRepeating"):
            collection = p["extractedFormat"].split(".", 1)[0]
            repeat_groups.setdefault((p["pageNumber"], collection), []).append(p)

    blocks = []
    block_counter = 0
    for (page_num, collection), columns in repeat_groups.items():
        base_y = min(c["position"]["y"] for c in columns)
        trailing = [
            p for p in placeholders
            if p["pageNumber"] == page_num and p["position"]["y"] > base_y
            and not p.get("isRepeating") and not p.get("isConditional") and not p.get("isPagination")
        ]
        if not trailing:
            continue
        trailing.sort(key=lambda p: p["position"]["y"])
        top = trailing[0]
        top_baseline = top["position"]["y"] + top["fontSize"] - 2
        block_counter += 1
        blocks.append({
            "blockId": f"trailing_{block_counter:03d}",
            "pageNumber": page_num,
            "collection": collection,
            "items": [
                {
                    "placeholderId": p["placeholderId"],
                    "dataField": p["extractedFormat"],
                    "x": p["position"]["x"],
                    "fontSize": p["fontSize"],
                    "baselineOffset": (p["position"]["y"] + p["fontSize"] - 2) - top_baseline,
                    "labelText": p.get("rowLabelText"),
                    "labelBox": p.get("rowLabelBox"),
                    "labelFontSize": p.get("rowLabelFontSize"),
                }
                for p in trailing
            ],
        })
    return blocks


def apply_collapsible_stacks(
    pdf_bytes: bytes,
    placeholders: list[dict[str, Any]],
    stacks: list[dict[str, Any]],
    placeholder_values: dict[str, str],
    fontsize: float = 9.0,
) -> bytes:
    """Insert only the non-empty members of each collapsible stack, compacted from
    the stack's top position - render_document must have already redacted (and
    skipped inserting) these placeholders' original occurrences via skip_keys."""
    if not stacks:
        return pdf_bytes
    placeholder_by_id = {p["placeholderId"]: p for p in placeholders}
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        for stack in stacks:
            page = doc[stack["pageNumber"] - 1]
            next_y = stack["topY"]
            for pid in stack["placeholderIds"]:
                placeholder = placeholder_by_id.get(pid)
                if not placeholder:
                    continue
                value = placeholder_values.get(placeholder["extractedFormat"], "")
                if not value:
                    continue
                page.insert_text(
                    (stack["x"], next_y + fontsize - 2),
                    str(value),
                    fontsize=fontsize,
                    fontname="helv",
                    color=(0, 0, 0),
                )
                next_y += stack["rowHeight"]
        return doc.tobytes()
    finally:
        doc.close()


def inject_pagination(pdf_bytes: bytes, placeholders: list[dict[str, Any]], fontsize: float | None = None) -> bytes:
    """Final pass, after all other rendering (including any page breaks from
    append_repeating_rows) so the true page count is known. render_document already
    redacted (blanked) the original {page_number}/{page_count} text as part of its
    normal pass - by now there's nothing left to search for, so this inserts at the
    placeholder's originally-extracted position instead. Continuation pages created
    by append_repeating_rows have no such placeholder at all (they're blank pages we
    created), so they're left without a page-number footer.

    Each number is drawn at its own placeholder's extracted font size (falling back
    to `fontsize` only if that's missing) rather than one fixed guess - e.g. "Page
    {page_number} of {page_count}" here was set in the template at 7pt, and a
    hardcoded 9pt made the digits visibly larger than the "Page"/"of" text around
    them."""
    pagination_placeholders = [
        p for p in placeholders
        if not p.get("isConditional") and (is_page_number_field(p["extractedFormat"]) or is_page_count_field(p["extractedFormat"]))
    ]
    if not pagination_placeholders:
        return pdf_bytes

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        total_pages = doc.page_count
        for p in pagination_placeholders:
            page_index = p["pageNumber"] - 1
            if page_index >= total_pages:
                continue
            size = p.get("fontSize") or fontsize or 9.0
            value = str(page_index + 1) if is_page_number_field(p["extractedFormat"]) else str(total_pages)
            doc[page_index].insert_text(
                (p["position"]["x"], p["position"]["y"] + size - 2),
                value, fontsize=size, fontname="helv", color=(0, 0, 0),
            )
        return doc.tobytes()
    finally:
        doc.close()


def _format_repeating_value(
    value: Any,
    subfield_name: str,
    date_format: str | None,
    currency_decimal_places: int,
    currency_thousands_separator: str,
) -> str:
    """Repeating-row items come from a nested array, not the dataset schema, so
    there's no declared field type to check - fall back to the subfield's own name
    to decide whether it looks like a date or an amount worth formatting."""
    name = subfield_name.lower()
    if date_format and ("date" in name or name.endswith("_dt") or name.endswith("_on")):
        formatted = format_date_value(value, date_format)
        if formatted is not None:
            return formatted
    if any(k in name for k in ("amount", "amt", "price", "total", "balance", "fee")):
        return format_currency_value(value, currency_decimal_places, currency_thousands_separator)
    return str(value)


def _row_height_for_columns(columns: list[dict[str, Any]], fallback_row_height: float) -> tuple[float, float]:
    """Derive row height/fontsize from the columns' own extracted font size rather
    than a single template-wide guess, so a row's spacing actually matches what's
    being drawn in it - avoids rows crowding into each other when the template's
    average font size doesn't match this particular row's actual font."""
    sizes = [c.get("fontSize") for c in columns if c.get("fontSize")]
    fontsize = max(sizes) if sizes else max(fallback_row_height / 1.5, 8.0)
    row_height = max(fontsize * 1.5, 12.0)
    return row_height, fontsize


def _render_trailing_block(
    doc: "fitz.Document",
    block: dict[str, Any],
    last_page: "fitz.Page",
    last_baseline: float,
    page_width: float,
    page_height: float,
    bottom_margin: float,
    top_margin: float,
    gap: float,
    placeholder_values: dict[str, str],
) -> None:
    """Redact this block's static labels at their original (template-fixed) spot
    and redraw the whole block - labels and values together, relative spacing
    preserved - immediately after the transaction table's actual last row, which
    may be on a later page than the block's original one if the table overflowed."""
    items = block["items"]
    original_page = doc[block["pageNumber"] - 1]
    for item in items:
        label_box = item.get("labelBox")
        if label_box:
            original_page.add_redact_annot(
                fitz.Rect(label_box["x0"], label_box["y0"], label_box["x1"], label_box["y1"]),
                fill=(1, 1, 1),
            )
    if any(item.get("labelBox") for item in items):
        original_page.apply_redactions()

    start_baseline = last_baseline + gap
    block_span = max((item["baselineOffset"] for item in items), default=0.0)
    target_page = last_page
    if start_baseline + block_span > page_height - bottom_margin:
        target_page = doc.new_page(width=page_width, height=page_height)
        start_baseline = top_margin

    for item in items:
        y = start_baseline + item["baselineOffset"]
        if item.get("labelText"):
            label_box = item.get("labelBox")
            label_x = label_box["x0"] if label_box else item["x"]
            target_page.insert_text(
                (label_x, y), item["labelText"],
                fontsize=item.get("labelFontSize") or item["fontSize"],
                fontname="helv", color=(0, 0, 0),
            )
        value = placeholder_values.get(item["dataField"], "")
        if value:
            target_page.insert_text(
                (item["x"], y), str(value),
                fontsize=item["fontSize"], fontname="helv", color=(0, 0, 0),
            )


def append_repeating_rows(
    pdf_bytes: bytes,
    placeholders: list[dict[str, Any]],
    record: dict[str, Any],
    row_height: float = 14.0,
    bottom_margin: float = 60.0,
    top_margin: float = 50.0,
    date_format: str | None = None,
    currency_decimal_places: int = 2,
    currency_thousands_separator: str = ",",
    trailing_blocks: list[dict[str, Any]] | None = None,
    placeholder_values: dict[str, str] | None = None,
) -> bytes:
    """After render_document has substituted the first item of each repeating row
    (via the normal placeholder_values path), insert one additional row per
    remaining item in record[collection] below the template's single prototype
    row. When a row would run into other content on the page (or off the bottom
    of it), a new blank page is appended and the remaining rows continue there.
    `row_height` is a fallback only - the real spacing is derived per group from
    that group's own font size (see _row_height_for_columns).

    Any trailing_blocks (e.g. a balance-summary box templated right below the
    table) are repositioned immediately after the table's real last row instead
    of staying at the template's fixed coordinates - see _render_trailing_block."""
    groups: dict[tuple[int, str], list[dict[str, Any]]] = {}
    for p in placeholders:
        if not p.get("isRepeating"):
            continue
        collection = p["extractedFormat"].split(".", 1)[0]
        groups.setdefault((p["pageNumber"], collection), []).append(p)

    if not groups:
        return pdf_bytes

    trailing_by_group = {(b["pageNumber"], b["collection"]): b for b in (trailing_blocks or [])}
    placeholder_values = placeholder_values or {}

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        for (page_num, collection), columns in groups.items():
            items = record.get(collection)
            n_items = len(items) if isinstance(items, list) else 0
            group_row_height, fontsize = _row_height_for_columns(columns, row_height)

            original_page = doc[page_num - 1]
            page_width, page_height = original_page.rect.width, original_page.rect.height
            base_y = min(c["position"]["y"] for c in columns)

            # Don't run into whatever else is drawn below the prototype row on its
            # original page - stop there and continue on a fresh page instead. A
            # trailing block (e.g. the balance summary) no longer anchors here - it
            # gets moved after the real last row below - so it's excluded from this
            # boundary, freeing the space it used to statically reserve; bottom_margin
            # is still an absolute floor so rows never run into footer content.
            trailing_ids = {item["placeholderId"] for item in trailing_by_group.get((page_num, collection), {}).get("items", [])}
            other_ys = [
                p["position"]["y"] for p in placeholders
                if p["pageNumber"] == page_num and p not in columns
                and p["position"]["y"] > base_y and p["placeholderId"] not in trailing_ids
            ]
            candidate_limit = (min(other_ys) - 8) if other_ys else (page_height - bottom_margin)
            page_limit = min(candidate_limit, page_height - bottom_margin)

            current_page = original_page
            current_limit = page_limit
            # `base_y` is the *top* of row 0's box (from extraction), but row 0's
            # text was actually drawn at its *baseline* - render_document inserts at
            # (rect.x0, rect.y1 - 2), i.e. near the bottom of that same box. Extra
            # rows must offset from that same baseline, not from the box's top,
            # otherwise each one lands a whole ascent short of a real line-height
            # below row 0 and visibly overlaps it.
            first_row_baseline = base_y + fontsize - 2
            # Row 0 always occupies its line whether or not it held real data (0 or 1
            # items) - the last-row tracking below starts from it either way, so a
            # trailing block always has a real "last row" position to anchor after.
            last_baseline = first_row_baseline
            last_page = current_page
            y = first_row_baseline + group_row_height

            if n_items > 1:
                for item in items[1:]:
                    if not isinstance(item, dict):
                        continue
                    if y + fontsize > current_limit:
                        current_page = doc.new_page(width=page_width, height=page_height)
                        current_page.insert_text(
                            (columns[0]["position"]["x"], 30),
                            "(continued)",
                            fontsize=8,
                            fontname="helv",
                            color=(0.35, 0.35, 0.35),
                        )
                        y = top_margin
                        current_limit = page_height - bottom_margin
                    for col in columns:
                        subfield = col["extractedFormat"].split(".", 1)[1]
                        value = item.get(subfield)
                        if value is None:
                            continue
                        text = _format_repeating_value(
                            value, subfield, date_format, currency_decimal_places, currency_thousands_separator
                        )
                        current_page.insert_text(
                            (col["position"]["x"], y),
                            text,
                            fontsize=fontsize,
                            fontname="helv",
                            color=(0, 0, 0),
                        )
                    last_baseline = y
                    last_page = current_page
                    y += group_row_height

            block = trailing_by_group.get((page_num, collection))
            if block and block.get("items"):
                _render_trailing_block(
                    doc, block, last_page, last_baseline, page_width, page_height,
                    bottom_margin, top_margin, gap=group_row_height * 1.4,
                    placeholder_values=placeholder_values,
                )
        return doc.tobytes()
    finally:
        doc.close()


def render_document(
    pdf_bytes: bytes,
    placeholder_values: dict[str, str],
    skip_keys: set[str] | None = None,
    right_margin: float = 36.0,
) -> bytes:
    """Take the original template PDF and replace each recognized placeholder
    occurrence in-place with its mapped data value (redact + insert text). The
    original placeholder syntax is always redacted (blanked) so it never leaks into
    output, even for a field with no value or no mapping at all. Keys in skip_keys
    are redacted the same way but never get a value inserted here - their
    positioning/value is handled by a dedicated later pass (e.g. collapsible address
    stacks, or pagination once the final page count is known).

    Each match is drawn back at its own span's original font size (not a fixed
    guess) so it matches whatever else shares that line/row - e.g. a repeating
    row's prototype (row 0, rendered here) must come out the same size as the
    extra rows append_repeating_rows draws below it from that same column's
    extracted font size, or the two visibly mismatch. A value too wide to fit
    before right_margin wraps onto extra lines instead of running off the page -
    long conditional-text sentences are the common case."""
    skip_keys = skip_keys or set()
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        for page in doc:
            page_width = page.rect.width
            for pattern in PLACEHOLDER_PATTERNS:
                text_instances = []
                page_text_dict = page.get_text("dict")
                for block in page_text_dict.get("blocks", []):
                    if block.get("type") != 0:
                        continue
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            span_size = float(span.get("size", 9.0))
                            for match in pattern.finditer(span.get("text", "")):
                                key = match.group(1).strip()
                                rects = page.search_for(match.group(0))
                                for rect in rects:
                                    page.add_redact_annot(rect, fill=(1, 1, 1))
                                    if key in skip_keys:
                                        continue
                                    value = placeholder_values.get(key, "")
                                    if value:
                                        text_instances.append((rect, str(value), span_size))
                page.apply_redactions()
                for rect, value, size in text_instances:
                    available_width = page_width - rect.x0 - right_margin
                    text_width = fitz.get_text_length(value, fontname="helv", fontsize=size)
                    if available_width > 0 and text_width > available_width:
                        line_height = size * 1.3
                        max_lines = int(text_width // available_width) + 2
                        box = fitz.Rect(rect.x0, rect.y0, page_width - right_margin, rect.y0 + line_height * max_lines)
                        page.insert_textbox(box, value, fontsize=size, fontname="helv", color=(0, 0, 0), align=0)
                    else:
                        page.insert_text(
                            (rect.x0, rect.y1 - 2),
                            value,
                            fontsize=size,
                            fontname="helv",
                            color=(0, 0, 0),
                        )
        return doc.tobytes()
    finally:
        doc.close()
