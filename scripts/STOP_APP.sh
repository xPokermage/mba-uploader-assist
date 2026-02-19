#!/usr/bin/env bash
# Stop running MBA Uploader Assist instances
pkill -f "python -m app.main" || true
