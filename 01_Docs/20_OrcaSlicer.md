# OrcaSlicer — configuração e conexão com a impressora

> **Por que este documento existe:** a atualização do OrcaSlicer para 2.5.3 apagou toda a
> configuração de impressora do usuário (`user/default/{machine,process,filament}` ficaram vazios e o
> backup automático também). Este documento permite reconstruir tudo em minutos, e registra as
> armadilhas que custaram horas.

---

# 1. Onde a configuração mora

```text
%APPDATA%\OrcaSlicer\
├── OrcaSlicer.conf                        preferências do app (tem checksum MD5 — não editar)
└── user\default\
    ├── machine\      perfis de impressora do usuário
    ├── machine\base\ perfis de fábrica (o Orca baixa e materializa aqui)
    ├── process\      perfis de processo do usuário
    ├── filament\     perfis de filamento do usuário
    └── physical_printer\  conexões de rede (host, API key, Web UI)
```

**Atualização do app apaga `user\default`.** Antes de atualizar, copie a pasta inteira.

---

# 2. Os quatro presets em uso

| Tipo | Nome | Herda de |
|---|---|---|
| Impressora | `Qidi X Pro 0.4 nozzle` | *(de fábrica, da Qidi)* |
| Processo | `0.20mm Standard @Qidi X Pro` | `0.20mm Standard @MyKlipper` |
| Filamento | `Anycubic PLA Silk` | `Generic PLA @System` |
| Física | `QIDI X-Pro (Moonraker)` | `Qidi X Pro 0.4 nozzle` |

O perfil de fábrica da Qidi para o X Pro confere com a máquina medida:
**área 220 × 150 mm, altura 158 mm, `gcode_flavor: klipper`**.

## 2.1 Campos obrigatórios (e o erro que eles causam quando faltam)

### `version`

Sem ele o Orca **rejeita o arquivo** e escreve no log:

```
invalid version  in config ...\user\default\machine\....json
```

O valor esperado é a versão de config do app instalado. Para o 2.5.3: **`02.08.01.55`**
(a mesma string aparece no binário `orca-slicer.exe`).

### `type` do preset físico

O valor correto é **`Physical_Printer`** (com maiúsculas e sublinhado), conforme
`PhysicalPrinter::save()` em `src/libslic3r/Preset.cpp`. O valor `physical_printer` **não** é
reconhecido e o preset é ignorado silenciosamente.

### `preset_names` e o nome composto

O preset físico declara para quais impressoras serve:

```json
"preset_names": ["Qidi X Pro 0.4 nozzle"]
```

Na interface ele aparece como **`<impressora> * <host>`** — o ` * ` é o separador do Orca
(`PhysicalPrinter::separator()`), não um erro de exibição.

### `print_host` e `print_host_webui`

| Campo | Formato | Exemplo |
|---|---|---|
| `print_host` | `host:porta`, **sem esquema** | `192.168.10.16:7125` |
| `print_host_webui` | **URL completa** | `http://192.168.10.16/` |

> **Armadilha:** o Orca grava `print_host_webui` como o *token* `fluidd` quando o host é
> configurado pela interface. Ele então monta `http://fluidd/`, tenta resolver esse nome no DNS do
> Windows e a aba **Device** falha com `ERR_NAME_NOT_RESOLVED`. Trocar o token pela URL resolve.

---

# 3. Cópia dos arquivos para reconstrução

`machine\base\Qidi X Pro 0.4 nozzle.json` — campos que importam:

```json
"printable_area": ["0x0", "220x0", "220x150", "0x150"],
"printable_height": "158",
"gcode_flavor": "klipper",
"machine_start_gcode": "PRINT_START BED=[bed_temperature_initial_layer_single] HOTEND=[nozzle_temperature_initial_layer] CHAMBER=[chamber_temperature]",
"print_host": "192.168.10.16:7125",
"print_host_webui": "http://192.168.10.16/"
```

O `PRINT_START` acima casa com a macro do Klipper, que aceita `BED=` e ignora `HOTEND=`/`CHAMBER=`.
A macro faz `M140`, `G28`, `M190`, carrega a malha e zera o extrusor; o aquecimento do bico vem nas
linhas seguintes do próprio gcode de início.

> **A linha do bico precisa ser `M109`, não `M104`.** O perfil de fábrica da Qidi trazia
> `M104 S[nozzle_temperature_initial_layer]` — que só define o alvo e **não espera** o bico atingir a
> temperatura, então o extrusor começa a purgar frio. Corrigido em 2026-12-14 para
> `M109 S[nozzle_temperature_initial_layer]`. Como a macro `PRINT_START` não trata `HOTEND=`, essa é
> a única linha que garante o bico quente antes da purga.

`physical_printer\QIDI X-Pro (Moonraker).json`:

```json
{
  "type": "Physical_Printer",
  "name": "QIDI X-Pro (Moonraker)",
  "from": "User",
  "version": "02.08.01.55",
  "preset_names": ["Qidi X Pro 0.4 nozzle"],
  "host_type": "moonraker",
  "print_host": "192.168.10.16:7125",
  "print_host_webui": "http://192.168.10.16/",
  "printhost_apikey": ""
}
```

Sem API key: o `moonraker.conf` da impressora autoriza a faixa `192.168.10.0/24`.

---

# 4. Valores calibrados que vão nos presets

| Parâmetro | Valor | Origem |
|---|---|---|
| Bico / mesa | 220 °C / 60 °C | PLA Silk Anycubic |
| Fluxo | **1,00** | recalibração do extrusor explica os +5,3 % medidos |
| Pressure advance | **0,03** | torre de PA com resfriamento |
| Perímetros | **3** | parede única não sustenta canto |
| Ventilador | 0 % na 1ª camada, 100 % depois | PLA colapsa sem resfriamento |
| Área de impressão | X ≤ 220, Y ≤ 150 | medida na máquina |

Detalhes em [19_Calibracao_PLA.md](19_Calibracao_PLA.md).

---

# 5. O `HTTP 413` no envio de arquivos

Sintoma: o Orca encontra a impressora, o botão Imprimir habilita, e o envio falha com

```
HTTP 413: <html><head><title>413 Request Entity Too Large</title></head>… nginx
```

Causa: o Orca envia pela **porta 80**, que é o nginx do Fluidd, e o `location /server` faz proxy para
o Moonraker. O nginx usa **1 MB** de corpo por padrão.

Correção em `/etc/nginx/sites-available/fluidd`:

```nginx
server {
    client_max_body_size 0;   # 0 = sem limite
    listen 80;
```

Aplicar com `nginx -t && systemctl reload nginx`. Script idempotente:
[`13_Camera/fix_nginx_upload.py`](../13_Camera/fix_nginx_upload.py).

> O mesmo limite quebrava o upload **pelo próprio Fluidd** para qualquer gcode acima de 1 MB.

---

# 6. Checklist depois de atualizar o Orca

1. Copiar `user\default` do backup (ou recriar os presets com este documento).
2. Conferir que `version` existe nos quatro arquivos.
3. Abrir o Orca e selecionar: impressora → processo → filamento → **conexão**.
4. Fatiar: se fatiar, o botão Imprimir habilita (ele fica desabilitado quando o fatiamento falha).
5. Enviar um arquivo de teste e confirmar que a aba **Device** abre o Fluidd.
