#!/usr/bin/env python3
"""Garante client_max_body_size 0 nos sites do nginx que fazem proxy do Moonraker.

Motivo: o nginx usa 1 MB por padrao para o corpo da requisicao, o que faz
qualquer gcode acima disso falhar com HTTP 413 (Request Entity Too Large),
tanto no upload do Orca quanto no do Fluidd.
"""
import glob
import os
import re
import shutil

CHANGED = []

for path in glob.glob("/etc/nginx/sites-enabled/*") + glob.glob("/etc/nginx/conf.d/*.conf"):
    if not os.path.isfile(path):
        continue
    try:
        src = open(path).read()
    except OSError:
        continue
    if "location /server" not in src and "7125" not in src:
        continue
    if "client_max_body_size" in src:
        print(f"ja configurado: {path}")
        continue
    backup = path + ".bak-413"
    if not os.path.exists(backup):
        shutil.copy2(path, backup)
    # insere logo apos a primeira abertura de bloco 'server {'
    new, n = re.subn(r"server\s*\{", "server {\n    client_max_body_size 0;", src, count=1)
    if n == 0:
        print(f"sem bloco server: {path}")
        continue
    open(path, "w").write(new)
    CHANGED.append(path)
    print(f"aplicado: {path}")

if not CHANGED:
    print("nada alterado")
