"""
excel_manager.py — Handles all Excel read/write operations for attendance records.

Sheet layout per class:
  Col A: Student Name
  Col B: Registration Number
  Col C onwards: Dates (YYYY-MM-DD) — "Present" or blank
"""

import os
from datetime import date
import openpyxl
from openpyxl.styles import (
    PatternFill, Font, Alignment, Border, Side
)
from openpyxl.utils import get_column_letter
from config import ATTENDANCE_FILE, CLASS_CATEGORIES


# ─────────────────────────────────────────────────────────────
# Style Helpers
# ─────────────────────────────────────────────────────────────

def _header_style(cell, bg="#6c63ff", fg="FFFFFF", bold=True):
    cell.fill = PatternFill("solid", fgColor=bg.lstrip("#"))
    cell.font = Font(bold=bold, color=fg, name="Calibri", size=11)
    cell.alignment = Alignment(horizontal="center", vertical="center")

def _present_style(cell):
    cell.fill = PatternFill("solid", fgColor="22c55e")
    cell.font = Font(bold=True, color="000000", name="Calibri", size=10)
    cell.alignment = Alignment(horizontal="center", vertical="center")

def _absent_style(cell):
    cell.fill = PatternFill("solid", fgColor="E5E7EB")
    cell.font = Font(color="374151", name="Calibri", size=10)
    cell.alignment = Alignment(horizontal="center", vertical="center")

def _thin_border():
    thin = Side(style="thin", color="2a2d3e")
    return Border(left=thin, right=thin, top=thin, bottom=thin)


# ─────────────────────────────────────────────────────────────
# Workbook Initialization
# ─────────────────────────────────────────────────────────────

def _fix_existing_row_fonts(wb):
    """
    Retroactively fix Name and Reg No columns in all class sheets
    so all existing student rows use black text instead of white/grey.
    Called once inside initialize_workbook on every app start.
    """
    black_font_name = Font(name="Calibri", size=10, color="000000")
    black_font_reg  = Font(name="Calibri", size=10, color="000000")

    for cls in CLASS_CATEGORIES:
        if cls not in wb.sheetnames:
            continue
        ws = wb[cls]
        for row_idx in range(2, ws.max_row + 1):
            name_cell = ws.cell(row=row_idx, column=1)
            reg_cell  = ws.cell(row=row_idx, column=2)
            # Only touch rows that actually have data
            if name_cell.value:
                name_cell.font = Font(
                    name="Calibri", size=10, color="000000",
                    bold=name_cell.font.bold if name_cell.font else False
                )
            if reg_cell.value and str(reg_cell.value) not in ("Reg No", ""):
                reg_cell.font = Font(
                    name="Calibri", size=10, color="000000",
                    bold=reg_cell.font.bold if reg_cell.font else False
                )


def initialize_workbook():
    """
    Create attendance.xlsx with one sheet per class if it doesn't exist.
    Always ensures every class sheet is present.
    Also repairs any existing student rows that have white/grey font (migration).
    """
    if os.path.exists(ATTENDANCE_FILE):
        wb = openpyxl.load_workbook(ATTENDANCE_FILE)
    else:
        wb = openpyxl.Workbook()
        # Remove default sheet
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    for cls in CLASS_CATEGORIES:
        if cls not in wb.sheetnames:
            ws = wb.create_sheet(title=cls)
            _setup_sheet_headers(ws)

    # Fix any existing rows that still have white/grey font
    _fix_existing_row_fonts(wb)

    try:
        wb.save(ATTENDANCE_FILE)
    except PermissionError:
        print(f"\n[!] ERROR: Could not save {ATTENDANCE_FILE}")
        print("[!] Please CLOSE the Excel file if it is open and try again.\n")
    finally:
        wb.close()


def _setup_sheet_headers(ws):
    """Write the fixed header row (Name, Reg No) to a new sheet."""
    ws.column_dimensions["A"].width = 25
    ws.column_dimensions["B"].width = 16
    ws.row_dimensions[1].height = 28

    headers = ["Student Name", "Reg No"]
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col, value=header)
        _header_style(cell)
        cell.border = _thin_border()


# ─────────────────────────────────────────────────────────────
# Student Management
# ─────────────────────────────────────────────────────────────

def add_student(name: str, reg_no: str, class_name: str) -> bool:
    """
    Add a new student row to the appropriate class sheet.
    Returns False if student already exists.
    """
    if not os.path.exists(ATTENDANCE_FILE):
        initialize_workbook()

    wb = openpyxl.load_workbook(ATTENDANCE_FILE)

    if class_name not in wb.sheetnames:
        ws = wb.create_sheet(title=class_name)
        _setup_sheet_headers(ws)
    else:
        ws = wb[class_name]

    # Check for duplicates
    for row in ws.iter_rows(min_row=2, max_col=2, values_only=True):
        if row[1] and str(row[1]).strip().upper() == reg_no.strip().upper():
            wb.close()
            return False  # Already registered

    next_row = ws.max_row + 1

    name_cell = ws.cell(row=next_row, column=1, value=name)
    name_cell.font = Font(name="Calibri", size=10, color="000000")
    name_cell.alignment = Alignment(vertical="center")
    name_cell.border = _thin_border()

    reg_cell = ws.cell(row=next_row, column=2, value=reg_no)
    reg_cell.font = Font(name="Calibri", size=10, color="000000")
    reg_cell.alignment = Alignment(horizontal="center", vertical="center")
    reg_cell.border = _thin_border()

    ws.row_dimensions[next_row].height = 22

    wb.save(ATTENDANCE_FILE)
    wb.close()
    return True


def get_all_students(class_name: str) -> list[dict]:
    """Return list of {name, reg_no} dicts for a class."""
    if not os.path.exists(ATTENDANCE_FILE):
        return []

    wb = openpyxl.load_workbook(ATTENDANCE_FILE, read_only=True)
    if class_name not in wb.sheetnames:
        wb.close()
        return []

    ws = wb[class_name]
    students = []
    for row in ws.iter_rows(min_row=2, max_col=2, values_only=True):
        if row[0] and row[1]:
            students.append({"name": str(row[0]), "reg_no": str(row[1])})

    wb.close()
    return students


def get_all_students_all_classes() -> list[dict]:
    """Return all students across all classes with their class info."""
    all_students = []
    for cls in CLASS_CATEGORIES:
        for student in get_all_students(cls):
            student["class"] = cls
            all_students.append(student)
    return all_students


# ─────────────────────────────────────────────────────────────
# Attendance Marking
# ─────────────────────────────────────────────────────────────

def _get_or_create_date_column(ws, today_str: str) -> int:
    """
    Find or create a column for today's date. Returns column index.
    """
    header_row = ws[1]
    for cell in header_row:
        if cell.value == today_str:
            return cell.column

    # Create new date column
    new_col = ws.max_column + 1
    ws.column_dimensions[get_column_letter(new_col)].width = 14

    date_cell = ws.cell(row=1, column=new_col, value=today_str)
    _header_style(date_cell, bg="#1e40af")
    date_cell.border = _thin_border()

    return new_col


def mark_present(name: str, reg_no: str, class_name: str) -> bool:
    """
    Mark a student as 'Present' for today in their class sheet.
    Returns True on success, False if already marked.
    """
    if not os.path.exists(ATTENDANCE_FILE):
        initialize_workbook()

    today_str = date.today().strftime("%Y-%m-%d")

    wb = openpyxl.load_workbook(ATTENDANCE_FILE)
    if class_name not in wb.sheetnames:
        wb.close()
        return False

    ws = wb[class_name]
    date_col = _get_or_create_date_column(ws, today_str)

    # Find student row
    student_row = None
    for row_idx in range(2, ws.max_row + 1):
        cell_reg = ws.cell(row=row_idx, column=2).value
        if cell_reg and str(cell_reg).strip().upper() == reg_no.strip().upper():
            student_row = row_idx
            break

    if student_row is None:
        wb.close()
        return False

    # Check if already marked
    existing = ws.cell(row=student_row, column=date_col).value
    if existing == "Present":
        wb.close()
        return False  # Already marked today

    mark_cell = ws.cell(row=student_row, column=date_col, value="Present")
    _present_style(mark_cell)
    mark_cell.border = _thin_border()

    wb.save(ATTENDANCE_FILE)
    wb.close()
    return True


def mark_absent_all(class_name: str):
    """Mark all unmarked students as 'Absent' for today."""
    if not os.path.exists(ATTENDANCE_FILE):
        return

    today_str = date.today().strftime("%Y-%m-%d")
    wb = openpyxl.load_workbook(ATTENDANCE_FILE)

    if class_name not in wb.sheetnames:
        wb.close()
        return

    ws = wb[class_name]
    date_col = _get_or_create_date_column(ws, today_str)

    for row_idx in range(2, ws.max_row + 1):
        if ws.cell(row=row_idx, column=1).value:
            cell = ws.cell(row=row_idx, column=date_col)
            if not cell.value:
                cell.value = "Absent"
                _absent_style(cell)
                cell.border = _thin_border()

    try:
        wb.save(ATTENDANCE_FILE)
    except PermissionError:
        print(f"\n[!] ERROR: Could not mark absent. Excel file is locked.")
    finally:
        wb.close()


# ─────────────────────────────────────────────────────────────
# Statistics
# ─────────────────────────────────────────────────────────────

def get_today_count(class_name: str) -> dict:
    """Return {present: N, total: N} for today's session."""
    if not os.path.exists(ATTENDANCE_FILE):
        return {"present": 0, "total": 0}

    today_str = date.today().strftime("%Y-%m-%d")
    wb = openpyxl.load_workbook(ATTENDANCE_FILE, read_only=True)

    if class_name not in wb.sheetnames:
        wb.close()
        return {"present": 0, "total": 0}

    ws = wb[class_name]
    date_col = None
    for cell in ws[1]:
        if cell.value == today_str:
            date_col = cell.column
            break

    total = 0
    present = 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0]:  # Has a name
            total += 1
            if date_col and len(row) >= date_col and row[date_col - 1] == "Present":
                present += 1

    wb.close()
    return {"present": present, "total": total}
