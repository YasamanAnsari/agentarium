"""Build data/core/processes.csv from APQC's cross-industry PCF workbook.

    uv run --with openpyxl python -m agentarium.pcf path/to/apqc_pcf_v8.xlsx

Run once per PCF release. The workbook is APQC's free download from https://www.apqc.org/pcf and is
not kept in this repository; data/core/PCF_NOTICE.txt carries the notice its license requires.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from agentarium import schema

CATEGORY = re.compile(r"[0-9]+\.0").fullmatch  # hierarchy ID of a level 1 element, and the name of its sheet
PROCESS_GROUP = re.compile(r"[0-9]+\.[1-9][0-9]*").fullmatch
PROCESS = re.compile(r"[0-9]+\.[1-9][0-9]*\.[0-9]+").fullmatch
COLUMNS = {"PCF ID": 0, "Hierarchy ID": 1, "Name": 2, "Element Description": 6}


def processes(workbook_path: Path) -> list[schema.Row]:
    """The categories (level 1) and process groups (level 2) of the workbook, as processes.csv rows.

    `includes` names a process group's level 3 processes, which say what the group covers more
    plainly than its description does.
    """
    from openpyxl import load_workbook

    rows: list[schema.Row] = []
    for sheet in load_workbook(workbook_path, read_only=True).worksheets:
        if not CATEGORY(sheet.title):
            continue
        cells = sheet.iter_rows(values_only=True)
        header = next(cells)
        if any(header[index] != name for name, index in COLUMNS.items()):
            raise ValueError(f"sheet {sheet.title}: columns {header} are not the PCF {schema.PCF_VERSION} layout")
        category = ""
        for cell in cells:
            pcf_id, hierarchy_id, name, definition = (str(cell[index] or "") for index in COLUMNS.values())
            if CATEGORY(hierarchy_id):
                category, level, parent = pcf_id, "1", ""
            elif PROCESS_GROUP(hierarchy_id):
                level, parent = "2", category
            elif PROCESS(hierarchy_id):
                rows[-1]["includes"] = "; ".join(filter(None, [rows[-1]["includes"], name.strip()]))
                continue
            else:
                continue  # activities and tasks: levels 4 and 5 are not used
            rows.append({
                "pcf_id": pcf_id, "hierarchy_id": hierarchy_id, "level": level, "name": name.strip(),
                "parent_pcf_id": parent, "definition": " ".join(definition.split()), "includes": "",
            })
    return rows


if __name__ == "__main__":
    catalog = schema.load()
    schema.write(catalog | {"processes": processes(Path(sys.argv[1]))})
