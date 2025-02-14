"""
Note templating module.

This module handles personalization of connection request notes using
template variables.
"""
from __future__ import annotations

import re
from .config import AppConfig


def extract_first_name(raw: str) -> str | None:
    """
    Extract a clean first name from potentially messy data.
    Preserves "Dr." title if present.
    """
    if not raw or not raw.strip():
        return None
    
    # Take only the first part before any comma
    name = raw.split(",")[0].strip()
    
    # Split into words
    words = name.split()
    if not words:
        return None
    
    # Check for Dr. title - preserve it
    has_dr_title = False
    if words[0].lower() in {"dr", "dr."}:
        has_dr_title = True
        words = words[1:]
    
    # Skip common prefixes/titles (excluding Dr. which we handle specially)
    skip_prefixes = {"mr", "mr.", "mrs", "mrs.", "ms", "ms.", "prof", "prof."}
    
    first_name = None
    for word in words:
        word_clean = word.strip().rstrip(".")
        if word.lower() in skip_prefixes or word_clean.lower() in skip_prefixes:
            continue
        first_name = word_clean
        break
    
    if not first_name:
        return None
    
    # Prepend Dr. if they had it
    if has_dr_title:
        first_name = f"Dr. {first_name}"
    
    return first_name


def validate_first_name(name: str | None) -> tuple[bool, str]:
    """
    Validate a first name.
    
    Returns (is_valid, reason).
    """
    if name is None:
        return False, "Could not extract first name"
    
    # Handle Dr. prefix
    check_name = name
    if check_name.startswith("Dr. "):
        check_name = check_name[4:]
    
    # Must be alphabetic only (allow hyphens for names like Mary-Jane)
    if not re.match(r"^[A-Za-z\-]+$", check_name):
        return False, "Name contains invalid characters"
    
    # Reasonable length
    if len(check_name) < 2 or len(check_name) > 15:
        return False, "Name length out of range"
    
    return True, "OK"


def render_note(config: AppConfig, payload: dict[str, str]) -> tuple[str | None, str | None]:
    """
    Render the note template with the payload data.
    
    Returns (rendered_note, error_reason).
    """
    template = config.notes.template
    
    first_name = payload.get("First name", "").strip()
    if not first_name:
        first_name = extract_first_name(payload.get("Name", ""))
    
    is_valid, reason = validate_first_name(first_name)
    if not is_valid:
        return None, reason
    
    rendered = template.replace("{{first_name}}", first_name)
    return rendered, None
