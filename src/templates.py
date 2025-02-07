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
    """
    if not raw or not raw.strip():
        return None
    
    # Take only the first part before any comma
    name = raw.split(",")[0].strip()
    
    # Split into words
    words = name.split()
    if not words:
        return None
    
    # Skip common prefixes/titles
    skip_prefixes = {"mr", "mr.", "mrs", "mrs.", "ms", "ms.", "dr", "dr.", "prof", "prof."}
    
    first_name = None
    for word in words:
        word_clean = word.strip().rstrip(".")
        if word.lower() in skip_prefixes or word_clean.lower() in skip_prefixes:
            continue
        first_name = word_clean
        break
    
    return first_name


def render_note(config: AppConfig, payload: dict[str, str]) -> tuple[str | None, str | None]:
    """
    Render the note template with the payload data.
    
    Returns (rendered_note, error_reason).
    """
    template = config.notes.template
    
    first_name = payload.get("First name", "").strip()
    if not first_name:
        first_name = extract_first_name(payload.get("Name", ""))
    
    if not first_name:
        return None, "Could not extract first name"
    
    rendered = template.replace("{{first_name}}", first_name)
    return rendered, None
