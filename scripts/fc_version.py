# -*- coding: utf-8 -*-
"""Run inside FreeCADCmd: write the real host version to OMNIFC_VERSION_OUT."""
import os
import json
import FreeCAD as App

target = os.environ["OMNIFC_VERSION_OUT"]
with open(target, "w", encoding="utf-8") as f:
    json.dump({"version": App.Version(), "home": App.getHomePath()}, f, ensure_ascii=False)
print("OMNIFC_VERSION_OK")
