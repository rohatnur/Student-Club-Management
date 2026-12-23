#!/usr/bin/env python
"""Runs the interface preview with sample data. No database is used."""
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "preview_site.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
