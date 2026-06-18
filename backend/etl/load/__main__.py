# -*- coding: utf-8 -*-

from __future__ import annotations

import sys

from etl.load.load import main

if __name__ == "__main__":
    sys.exit(main() or 0)
