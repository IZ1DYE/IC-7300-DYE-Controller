#!/usr/bin/env python3
import ic7300_eqsl
import ic7300_marine
import ic7300_deepcw
import ic7300_cw_afc
import ic7300_qrz_xml
import ic7300_marconi
import ic7300_eqsl_inbox
import ic7300_radio_tools
import ic7300_updates
import argparse
import base64
import collections
import datetime as dt
import errno
import http.server
import io
import json
import math
import os
import pathlib
import queue
import re
import runpy
import select
import signal
import socket
import statistics
import struct
import subprocess
import tempfile
import threading
import time
import wave
import zlib

import numpy as np
from urllib.parse import parse_qs, urlsplit

import ic7300_adif
import ic7300_minilog
from ic7300_dx_cluster import Cluster, RbnBandmap, OfficialRbn, RBN_BANDS, RBN_SPEEDS
import ic7300_ft8_tx
import ic7300_ft8_tone
import ic7300_ft8_auto
import ic7300_msk_tx
import ic7300_globe
import ic7300_rbn
from ic7300_i18n import browser_language_script, current_language, save_language
import ic7300_js8
import ic7300_aprs
import ic7300_js8_tx
from ic7300_bands import FT4_BANDS, MSK144_BANDS, RTTY_BANDS, SLOT_SECONDS, SSTV_BANDS, WSPR_BANDS, display_mhz, rtty_preset
from ic7300_rtty import RTTY_MODES, RTTY_PROFILES, RTTYDecoder
from ic7300_sstv import RX_MODES as SSTV_RX_MODES, SSTVDecoder

RATE = 12000
FT8_DECODE_TIMEOUT = 30
FT8_PREVIEW_ENGINE = pathlib.Path.home() / ".local/bin/ic7300-ft8-preview"
SSTV_ARCHIVE = pathlib.Path(__file__).resolve().parent / "sstv-images"
SSTV_ARCHIVE_NAME = re.compile(r"\d{8}T\d{6}\.\d{6}Z-\d{1,12}-[A-Za-z0-9-]+\.png")
LIVE_AUDIO_BYTES = RATE * 2 // 50
SPECTRUM_BYTES = 2048 * 2
SPECTRUM_HOP_BYTES = 768 * 2
DECODE = re.compile(r'^\d{6}\s+([+-]?\d+)\s+([+-]?[\d.]+)\s+(\d+)\s+[~+]\s+(.+)$')
WSPR_DECODE = re.compile(r'^\d{4}\s+([+-]?\d+)\s+([+-]?[\d.]+)\s+(\d+\.\d+)\s+[+-]?\d+\s+(.+)$')
MSK144_DECODE = re.compile(r'^\*\*\*\s+(\d{6})\s+([+-]?\d+)\s+([+-]?[\d.]+)\s+(\d+)\s+[&^]\s+(\S.*)')
MSK144_WORKER = pathlib.Path.home() / ".local/bin/msk144decoder"
TRV_IF = 28_000_000
TRV_PROFILES = (144, 432, 1296, 2320, 5760, 10368, 24048)
VFO_STEPS = (1, 10, 100, 1000, 10000, 100000)
RADIO_MODES = ("USB", "LSB", "CW", "CWR", "FM", "AM", *RTTY_MODES)
RF_POWER = b"\x14\x0a"
DATA_MOD_SOURCES = {0: "MIC", 1: "ACC", 2: "MIC/ACC", 3: "USB", 4: "MIC/USB"}
FT8_POWER_MAX = 127
TRV_POWER_MAX = 12
CALLSIGN = ic7300_adif.CALLSIGN
CIV_BAUD_RATES = (4800, 9600, 19200, 38400, 57600, 115200)

PAGE = r"""<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>IC-7300 DYE-Controller V1.0</title><style>
:root{color-scheme:dark;font:16px system-ui;background:#101820;color:#edf4fa}
main{max-width:780px;margin:3rem auto;padding:0 1rem}header,section{background:#192633;padding:1.2rem;border-radius:12px;margin-bottom:1rem}
h1,h2{margin:0 0 .7rem}
.radio-display{background:#090d11;border:1px solid #3c6175;border-radius:8px;padding:clamp(.65rem,3vw,1.35rem);margin-bottom:.75rem}
.radio-indicators{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap}
.radio-indicators span,.radio-indicators button{font:600 .85rem monospace;color:#b1d6e8;border:1px solid #304f61;border-radius:4px;padding:.2rem .4rem}
.radio-indicators #mode{color:#edfbff;background:#18384b}
.radio-indicators time{margin-left:auto;font: .85rem monospace;color:#c5d8e6}
.frequency-line{display:flex;align-items:baseline;gap:.55rem;margin:.5rem 0}
#vfo{font:700 clamp(1.5rem,7vw,4.2rem) monospace;color:#f1f8fb;letter-spacing:-.04em;font-variant-numeric:tabular-nums}
#vfo-detail{font: .85rem monospace;color:#a8bdcd}
.display-footer{display:flex;justify-content:space-between;align-items:center;gap:.5rem;flex-wrap:wrap}
#ft8-display{font:600 .85rem monospace;color:#83edff}
#cw-display[hidden],#ft8-results[hidden],#ft8-config-open[hidden]{display:none}
.vfo-button{padding:0;border:0;background:transparent;text-align:left;cursor:pointer}
.meter{display:flex;align-items:center;gap:.65rem;margin:.5rem 0 .75rem;color:#c5d8e6;font:.8rem monospace}
.meter-track{width:min(270px,52vw);height:.55rem;background:#1a2934;border-radius:2px;overflow:hidden}
#meter-level{display:block;height:100%;width:0;background:#69c5fa}
dialog{max-width:min(420px,90vw);border:1px solid #3c6175;border-radius:8px;background:#101b25;color:#edf4fa}
#js8-chat{width:min(580px,86vw);max-width:90vw}
#js8-chat-history{max-height:42vh;overflow:auto;list-style:none;padding:0;margin:.8rem 0}
#js8-chat-history li{padding:.55rem .65rem;margin:.35rem 0;border:1px solid #37566b;border-radius:8px;overflow-wrap:anywhere}
#js8-chat-history li[data-direction="SIM"]{margin-left:1.75rem;background:#184365}
#js8-chat-history small{display:block;color:#a8c9db;margin-bottom:.3rem}
#js8-chat-form textarea{display:block;box-sizing:border-box;width:100%;margin:.4rem 0 .65rem;padding:.55rem;border:1px solid #416581;border-radius:6px;background:#101b25;color:#edf4fa;font:inherit;resize:vertical}
#js8-chat-status{margin-left:.5rem}
#js8-cq[aria-pressed=true]{background:#184e87;border-color:#65aaff;color:#fff}
dialog::backdrop{background:#0009}.band-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:.45rem;margin:1rem 0}
.band-grid button{cursor:pointer;background:#243744;color:#edf4fa}.band-grid button:hover{background:#315772}
.band-grid button small{display:block;color:#a8d7e9;font-size:.7rem;white-space:nowrap;margin-top:.25rem}
#modes{box-sizing:border-box;width:min(28rem,94vw);max-width:94vw;max-height:94dvh;padding:1rem;overflow-y:auto}
#modes h2{margin:0}
#modes .band-grid button{min-width:0;min-height:42px;padding:.4rem .15rem;font-size:.95rem}
#modes .marine-modes legend{color:var(--cyan)}
#modes .marine-modes button[aria-pressed=true],.radio-indicators #mode.marine-active{background:#166abb;border-color:#64b7ff}
.mode-group{min-width:0;margin:.8rem 0;padding:0;border:0}
.mode-group legend{padding:0;color:var(--muted);font-size:.85rem}
.mode-group .band-grid{grid-template-columns:repeat(4,minmax(0,1fr));margin:.35rem 0 0}
.mode-group:first-of-type .band-grid,.marine-modes .band-grid{grid-template-columns:repeat(3,minmax(0,1fr))}
@media(max-width:365px){#modes{padding:.75rem}#modes .band-grid{gap:.3rem}#modes .band-grid button{font-size:.84rem;padding:.3rem .1rem}}
.vfo-controls{display:flex;align-items:center;gap:.45rem;margin:.5rem 0}select{font:inherit;padding:.45rem;border-radius:6px}
.rx-controls{display:flex;gap:.45rem;margin:.5rem 0;flex-wrap:wrap}
.rx-controls button[aria-pressed=true]{background:#205977;border-color:#76c2e8;color:#fff}
#frequency-keypad{display:block}#frequency-mhz{display:block;width:100%;box-sizing:border-box;margin:.4rem 0;font:1.55rem monospace}
#frequency-keys{grid-template-columns:repeat(3,1fr)}#frequency-error{display:block;margin-top:.5rem}
small,#rx{color:#abbbcc}form{display:flex;gap:.5rem;flex-wrap:wrap;margin-top:1rem}input,button{font:inherit;padding:.45rem .7rem;border:1px solid #53697c;border-radius:6px}
table{width:100%;border-collapse:collapse;font:14px monospace}td,th{text-align:left;padding:.45rem;border-bottom:1px solid #344655}.cq{color:#a7efa8}#rows tr.ft8-historical{color:#9aafbf;background:#101b27}#rows tr.ft8-historical td:first-child{color:#86a0b2}#rows tr.ft8-historical.ft8-directed{background:#152638} .scroll{overflow:auto;max-height:430px}
:is(#cq-only,#globe-cq-only)[aria-pressed="true"]{background:#164b83;border-color:#6ebcff;color:#fff}
#ft8-globe{width:min(42rem,calc(100vw - 3rem));box-sizing:border-box}
#ft8-globe .globe-title{display:flex;align-items:center;justify-content:space-between;gap:1rem}
#ft8-globe .globe-title h2{margin:.35rem 0}
#globe-close{min-width:2.5rem;min-height:2.5rem;padding:0;font-size:1.55rem;line-height:1}
#ft8-globe svg{display:block;width:min(100%,24rem);height:auto;margin:auto;touch-action:none;user-select:none;cursor:grab}
#ft8-globe svg.dragging{cursor:grabbing}
#dx-rbn .rbn-band{display:inline-flex;gap:.55rem;align-items:center;margin:.55rem 0}
#dx-rbn .rbn-members{display:flex;flex-wrap:wrap;gap:.4rem;margin:.35rem 0}#dx-rbn .rbn-members button[aria-pressed="true"]{background:#184b7b;border-color:#65aaff;color:#fff} #rbn-official-spots{display:grid;gap:.25rem;max-height:17rem;overflow:auto} #rbn-spots{display:grid;gap:.25rem;max-height:22rem;overflow:auto}
#rbn-spots button,#rbn-official-spots button,.rbn-columns{display:grid;grid-template-columns:3.3rem minmax(0,1.3fr) minmax(0,1fr) minmax(0,.65fr) 6.1rem;align-items:center;gap:.35rem;text-align:left;width:100%;box-sizing:border-box;font: .8rem ui-monospace,monospace}
#rbn-spots .rbn-badges{display:flex;gap:.25rem;justify-content:flex-end;align-items:center}#rbn-spots .rbn-badges .eqsl-inline{margin:0} .mc-badge{display:inline-block;border:1px solid #e8ba6a;background:#523b20;color:#ffe0a2;border-radius:4px;padding:1px 5px;font-size:.72rem} #rbn-spots button span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap} 
#rbn-spots button[aria-pressed="true"],#rbn-open[aria-pressed="true"]{background:#184b7b;border-color:#65aaff;color:#fff}
.rbn-columns{padding:.35rem .7rem;color:var(--muted)}
#rbn-cw-slot:empty{display:none}#rbn-home-link{width:100%;text-align:left;color:#a6f1dc}#rbn-home-link[hidden]{display:none}
#rbn-cw-slot .rf-panel{margin:.75rem 0 0;padding:.6rem}
#rbn-cw-slot .rbn-band{margin:.3rem 0;gap:.25rem;font-size:.8rem}
#rbn-cw-slot .rbn-band select{max-width:7rem;font-size:.8rem;padding:.3rem}
#rbn-cw-slot #rbn-spots{max-height:17rem}
.receiver-right,.audio-pane,.spot-slot{min-width:0}
.spot-slot:empty{display:none}
.audio-pane>.ft8-heading{margin:.5rem 0}
.spot-panel{position:relative;min-width:0}
.spot-panel[open]>summary{padding-right:10rem;min-height:2.2rem;display:flex;align-items:center}
.spot-panel .spot-actions{position:absolute;right:.65rem;top:.5rem;display:flex;gap:.35rem}
.spot-panel:not([open]) .spot-actions{display:none}
.spot-actions button{padding:.35rem .65rem;font-size:.8rem}
.spot-actions button[aria-pressed="true"]{background:#184b7b;border-color:#65aaff;color:#fff}
.live-panel[data-spot-open] .decoder-pane{position:static;max-height:none;overflow:visible}
.live-panel[data-cw][data-spot-open] .cw-transcript{min-height:6rem;max-height:10rem}
.live-panel[data-spot-open] #dx-home:has(> #dx-cluster:not([open])),.live-panel[data-spot-open] #rbn-home:has(> #dx-rbn:not([open])){display:none}
.live-panel[data-spot-swapped] .receiver-right .audio-pane .plots{padding:.75rem}
.live-panel[data-spot-swapped] .receiver-right .audio-pane .plot-controls{font-size:.85rem}
.live-panel[data-spot-swapped] .receiver-right .audio-pane #spectrum{max-height:100px}
.live-panel[data-spot-swapped] .receiver-right .audio-pane #waterfall{max-height:180px}
#spot-full-dialog{box-sizing:border-box;width:calc(100vw - 1.5rem);max-width:none;height:calc(100dvh - 1.5rem);max-height:none;padding:1rem;overflow:auto}
#spot-full-dialog::backdrop{background:#08111be8}
#spot-full-dialog .spot-full-title{display:flex;align-items:center;justify-content:space-between;gap:1rem;color:var(--cyan);position:sticky;top:0;background:var(--panel);z-index:2;padding:.35rem 0 .75rem}
#spot-full-dialog .spot-full-title h2{margin:0;font-size:1.25rem}
#spot-full-dialog .spot-panel{margin:0;padding:1rem;border:none}
#spot-full-dialog .spot-panel>summary,#spot-full-dialog .spot-actions{display:none}
#spot-full-dialog #rbn-spots,#spot-full-dialog #dx-cluster .scroll{max-height:calc(100dvh - 15rem);overflow:auto}
#spot-full-dialog #dx-cluster table{width:100%}
@media(max-width:550px){.spot-panel[open]>summary{padding-right:7.7rem}.spot-actions button{padding:.3rem .45rem}#spot-full-dialog{width:calc(100vw - .5rem);height:calc(100dvh - .5rem);padding:.5rem}}
.live-panel[data-cw][data-spot-open] #cw-transcript{min-height:6rem;max-height:10rem}
@media(max-width:480px){#rbn-spots button,#rbn-official-spots button,.rbn-columns{grid-template-columns:2.7rem minmax(0,1fr) minmax(0,1fr) 3rem 5.3rem;font-size:.74rem;gap:.2rem}}
#dx-cluster .dx-controls,#dx-source-form:not([hidden]),#dx-manual:not([hidden]){display:flex;align-items:center;gap:.65rem;flex-wrap:wrap}
#dx-cluster .dx-controls{margin-top:.7rem}
#dx-connect[data-connected]{background:#164b83;border-color:#6ebcff;color:#fff}
#dx-manual input[type=number]{width:6rem}
#dx-cluster .scroll{max-height:53vh;overflow:auto}
#ft8-globe .globe-controls{display:flex;flex-wrap:wrap;gap:.45rem;align-items:center;margin:.45rem 0}
#ft8-globe [data-spot]{cursor:pointer}
tr.ft8-directed{background:#173651} .ft8-directed-label{white-space:nowrap;color:#9bdaff;font-weight:700}
.cq-pick{font:inherit;color:inherit;background:transparent;border:0;padding:0;text-align:left;text-decoration:underline;cursor:pointer}
#waterfall[data-tx-tone]{cursor:crosshair}
.waterfall-wrap,.audio-plot{position:relative}
.rtty-marker{position:absolute;inset-block:0;left:var(--tone-position);width:2px;background:currentColor;box-shadow:0 0 0 1px #0b1520;pointer-events:none}
.rtty-marker span{position:absolute;top:.3rem;left:50%;transform:translateX(-50%);padding:.12rem .25rem;border-radius:3px;background:#0b1520;font:700 .75rem monospace}
#cw-skimmer-markers{position:absolute;inset:0;pointer-events:none}
.cw-skimmer-marker{position:absolute;inset-block:0;left:var(--tone-position);transform:translateX(-50%);width:2px;background:currentColor;box-shadow:0 0 0 1px #0b1520;pointer-events:none}
.cw-skimmer-marker span{position:absolute;top:.15rem;left:50%;transform:translateX(-50%);padding:.1rem .22rem;border-radius:3px;background:#0b1520;font:700 .75rem monospace;white-space:nowrap}
#cw-skimmer-controls[hidden]{display:none}
#cw-skimmer-controls button[aria-pressed="true"]{background:#166abb;border-color:#64b7ff;color:white}
#rtty-mark{color:#ffcf73}#rtty-space{color:#5cd8ff}
.audio-plot[data-rtty-center] canvas{cursor:crosshair}
#rtty-center[hidden]{display:none}
#sstv-panel{margin-top:.75rem}
#sstv-image{display:block;width:min(100%,480px);height:auto;margin:.5rem auto;background:var(--well);image-rendering:auto}
#sstv-image[hidden]{display:none}
#sstv-lock[aria-pressed="true"],#sstv-wait[aria-pressed="true"]{background:#166abb;border-color:#64b7ff;color:white}
#cw-auto[aria-pressed="true"],#rtty-afc[aria-pressed="true"],#cw-skimmer-toggle[aria-pressed="true"],#cw-ai[aria-pressed="true"]{background:#166abb;border-color:#64b7ff;color:white}
#cw-ai{min-width:6.4em;white-space:nowrap}
#cw-ai-status{color:var(--cyan);font-size:.8rem;margin:0 0 .45rem}
#cw-ai-status[data-error]{color:#ffcb83}
#ft8-tone-preview{position:absolute;inset-block:0;width:1.67%;border:1px dashed #6de5ff;background:#6de5ff25;pointer-events:none}
#ft8-tone-preview[hidden]{display:none}
#ft8-rx-marker{position:absolute;inset-block:0;width:2px;transform:translateX(-50%);background:#4cf19a;pointer-events:none}
#ft8-rx-marker[hidden]{display:none}
#ft8-tx-marker{position:absolute;inset-block:0;width:2px;transform:translateX(-50%);background:#ff4d5e;box-shadow:0 0 0 1px #0b1520;pointer-events:none}
#ft8-tx-panel input[type="checkbox"]{width:auto;accent-color:#329bff}
#ft8-tx-panel{margin:.8rem 0 0;padding:.75rem;border:1px solid var(--line);border-radius:9px}
#ft8-tx-panel input{width:7rem}
#ft8-tx-enable[aria-pressed=true]{background:#164b83;border-color:#6ebcff;color:#fff}
#ft8-tx-send[data-wait]{background:#164b83;border-color:#6ebcff;color:#fff;opacity:1}
#ft8-tx-send[data-on-air]{background:#8c263a;border-color:#ff8293;color:#fff;opacity:1}
#ft8-qso-layout{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:1rem;margin:.75rem 0}
#ft8-tx-choices{display:grid;gap:.45rem;align-self:start}
#ft8-qso-chat{margin:0;padding:.75rem;border:1px solid #2e4658;border-radius:10px;background:#0b1520}
#ft8-qso-chat h3{margin:0 0 .65rem;font-size:1rem;color:#a6f1dc}
#ft8-chat-rows{display:grid;gap:.35rem;overflow:auto;max-height:18rem}
.ft8-chat-row{display:grid;grid-template-columns:6.7rem 2rem 4.4rem minmax(0,1fr);align-items:baseline;gap:.45rem;
 padding:.35rem .4rem;border-bottom:1px solid #294457;font:.86rem monospace}
.ft8-chat-row time{color:#abcdde}.ft8-chat-row strong{color:#a6f1dc}.ft8-chat-row[data-tx] strong{color:#ffb7a3}
.ft8-chat-tone{color:#abcdde;white-space:nowrap}.ft8-chat-row span{overflow-wrap:anywhere}#ft8-chat-empty{margin:.5rem 0;color:#abcdde}
@media(max-width:620px){#ft8-qso-layout{grid-template-columns:1fr}.ft8-chat-row{grid-template-columns:6rem 1.6rem 4.2rem minmax(0,1fr)}}
#ft8-tx-choices button{min-height:2.4rem;overflow-wrap:anywhere}
#ft8-tx-choices button[aria-pressed=true]{background:#164b83;border-color:#6ebcff;color:#fff}
.plots{margin:.75rem 0 1rem}.plots canvas{display:block;width:100%;background:#0b1520}.scale{display:flex;justify-content:space-between;font:12px monospace;color:#abbbcc;margin-top:.35rem}
.slot-progress{margin:.8rem 0 1rem}.slot-progress[hidden]{display:none}.slot-progress progress{width:100%;height:.65rem;display:block;appearance:none;border:0;border-radius:4px;overflow:hidden;background:#1a2934;color:#329bff}
.slot-progress progress::-webkit-progress-bar{background:#1a2934}.slot-progress progress::-webkit-progress-value{background:#329bff}.slot-progress progress::-moz-progress-bar{background:#329bff}
.slot-progress-text{display:flex;justify-content:space-between;gap:.45rem;flex-wrap:wrap;font: .8rem monospace;color:#b1d6e8;margin-top:.4rem}
.ft8-heading{display:flex;justify-content:space-between;align-items:center;gap:.6rem;flex-wrap:wrap}
.ft8-identity{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap}
.ft8-identity[hidden]{display:none}
.ft8-identity input{width:9ch;text-transform:uppercase}
.adif-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(12rem,1fr));gap:.6rem}
.adif-fields label{display:grid;gap:.25rem}
.adif-fields input{width:100%;min-width:0}
#locator-value{text-transform:uppercase}
.plot-controls{display:flex;align-items:center;gap:.5rem;flex-wrap:wrap;margin-bottom:.5rem}
.plot-controls input{padding:0;max-width:100%;accent-color:#329bff}
#pcm-level[data-clipped]{color:#ffaf74}
#spectrum[data-cw]{cursor:crosshair}
#cw-center input{width:5rem}
.country{white-space:nowrap}.country img{width:24px;height:16px;image-rendering:pixelated;vertical-align:middle;margin-right:.45rem}
:root{background:#10171d;color:#e7f2f6}
main{max-width:1000px;margin:4vh auto;padding:0 clamp(12px,3vw,26px)}
.panel-title{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:0;background:none;margin:0 0 16px}
.panel-title h1{font-size:1.45rem;margin:0}.panel-title span,.caption{color:#a7bac5}
.live-panel{background:#091114;border:1px solid #33515b;border-radius:20px;padding:clamp(14px,4vw,27px);box-shadow:0 15px 40px #0005}
.radio-display{background:none;border:0;border-radius:0;padding:0;margin:0}
.radio-indicators{gap:.65rem}.radio-indicators time{margin-left:auto}
.caption{font-size:.77rem;letter-spacing:.045em}
button,select{background:#182932;color:inherit;border:1px solid #48636d;border-radius:7px;cursor:pointer}
button:disabled{cursor:default}
.radio-indicators button,.radio-indicators #mode{color:#e7f2f6;background:#182932;padding:7px 12px;border:1px solid #48636d;border-radius:7px}
.frequency-line{display:grid;justify-items:start;gap:.2rem;margin:.9rem 0 .45rem}
#vfo{font:700 clamp(1.7rem,8vw,4.9rem)/1.2 ui-monospace,monospace;color:#aaf2da;letter-spacing:-.08em}
#vfo.vfo-button{padding:0;border:0;background:transparent}
#vfo[data-tx]{color:#ff5757}
#vfo-detail{font: .77rem system-ui;letter-spacing:.045em;color:#a7bac5}
.meter{margin:.65rem 0 .95rem}.meter-track{background:#294047;border-radius:8px}#meter-level{background:#74d7ba}
.receiver-controls{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;margin-bottom:.75rem}
.receiver-controls .vfo-controls,.receiver-controls .rx-controls{margin:0;flex-wrap:wrap}
.rf-power{display:inline-flex;align-items:center;gap:.45rem;flex-wrap:wrap}
.rf-power input{width:7rem;max-width:100%;padding:0;accent-color:#329bff}
.rx-controls button[aria-pressed=true]{background:#143d3d;color:#a6f1dc;border-color:#509481}
.display-footer{justify-content:flex-end}.display-footer #ft8-display{margin-right:auto}
#feedback{margin:.5rem 0 1rem}#feedback:empty,#ft8-display:empty{display:none}
.ft8-heading{margin-top:1.1rem}.ft8-heading h2{font-size:1rem;margin:0}
.plots canvas{background:#091c24}
.rf-panel{margin:1rem 0}.rf-panel summary{cursor:pointer;color:#aaf2da}
.rf-panel canvas{display:block;width:100%;height:auto;background:#091c24}
.rf-panel p{margin:.5rem 0;color:#a7bac5;font-size:.85rem}
:root{background:#08111b;color:#eef5fc;--panel:#101f2d;--well:#0b1722;--line:#30485a;--muted:#9fb6c8;--mint:#9cf1d5;--cyan:#5cd8ff;--trace:#ff9575}
main{max-width:1390px;margin:18px auto;padding:0 clamp(10px,2vw,24px)}
.panel-title{padding:.65rem .9rem;background:#194577;border:1px solid #397db1;border-bottom:3px solid var(--cyan);border-radius:9px 9px 0 0;flex-wrap:wrap}
.panel-title h1{font-size:clamp(1rem,2.1vw,1.35rem);margin-right:auto}.panel-title time{font:.83rem ui-monospace,monospace;cursor:pointer}
.panel-title a{color:#d7f0ff;text-underline-offset:.2em}
.live-panel{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);align-items:start;gap:14px;padding:0;border:0;background:none;box-shadow:none}
.receiver-stack,.decoder-pane{min-width:0}
.radio-card,.plots,.rf-panel,.decoder-pane{background:var(--panel);border:1px solid var(--line);border-radius:13px;padding:clamp(.65rem,1.4vw,1rem)}
.radio-card{margin:0 0 14px}.plots{margin:14px 0 0}.rf-panel{margin:14px 0 0}
button,select,input{background:#182e40;border-color:var(--line)}
button:hover:not(:disabled),button:focus-visible,select:focus-visible,input:focus-visible{border-color:var(--cyan)}
.radio-indicators #mode{background:#234565;border-color:#65b9ff}
.radio-indicators #filter{background:#213d55;border-color:#63b0d1}
.radio-indicators #band-open{background:#2c3c63;border-color:#8ea6ee;padding:7px 12px}
.frequency-line{background:var(--well);border-radius:9px;padding:.55rem .8rem}
#vfo{font:700 clamp(1.7rem,5.4vw,4.35rem)/1.15 ui-monospace,monospace;letter-spacing:-.05em;color:var(--mint)}
#vfo[data-tx]{color:#ff7580}.meter-track{background:#263b4b;width:min(410px,70%);height:9px}
#meter-level{background:linear-gradient(90deg,#5cd8ff 0 28%,#9cf1d5 28% 50%,#ffd077 50% 83%,#ff7580 83%);background-size:var(--meter-scale,100%) 100%}
.ft8-heading h2,.decoder-pane h2{color:var(--cyan);font-size:1.04rem;margin:0}
.plots>.ft8-heading,#ft8-results>.ft8-heading{margin:.05rem 0 .7rem}
.plots canvas,.rf-panel canvas{background:var(--well)}
.plots .scale{margin-top:.45rem}
.decoder-pane h2{margin-bottom:.75rem}
.decoder-pane dl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);margin:0}
.decoder-pane dt,.decoder-pane dd{margin:0;padding:.65rem 0;border-bottom:1px solid var(--line);font-size:.85rem}
.decoder-pane dt{color:var(--muted)}.decoder-pane dd{text-align:right;overflow-wrap:anywhere}
.decoder-pane .ft8-identity,.decoder-pane #ft8-tx-panel{border-top:1px solid var(--line);padding-top:.75rem;margin:.75rem 0 0}
.decoder-pane table{font-size:12px}.decoder-pane td,.decoder-pane th{padding:.42rem .28rem;border-color:var(--line)}
.decoder-pane .country{white-space:normal}.decoder-pane .country img{width:18px;height:12px}
.cq{color:var(--mint)}dialog{background:var(--panel);border-color:#4b6f90}.band-grid button{background:#1b3247;border-color:#416581}
#cw-display>.ft8-heading{margin:.05rem 0 .7rem;gap:.45rem}
#cw-clear{min-height:2.4rem;padding:.4rem .8rem;border-color:#6292b5;font-weight:650}
#cw-clear[hidden]{display:none}
.cw-readouts{display:flex;flex-wrap:wrap;gap:.45rem}
.cw-readouts span{padding:.3rem .55rem;border:1px solid var(--line);border-radius:5px;color:var(--cyan);font:600 .85rem monospace}
.cw-transcript{margin:0;padding:.85rem;min-height:6rem;max-height:18rem;overflow:auto;background:var(--well);border:1px solid var(--line);border-radius:8px;color:var(--mint);font:600 clamp(1rem,1.7vw,1.25rem)/1.55 monospace;white-space:pre-wrap;overflow-wrap:anywhere}
.cw-transcript[data-waiting]{color:var(--muted);font-weight:400}
#cw-skimmer-rows{display:grid;gap:.75rem;min-width:0}
.cw-channel{min-width:0;background:var(--well);border:1px solid var(--line);border-radius:8px;overflow:hidden}
.cw-channel header{display:flex;align-items:baseline;gap:.4rem .8rem;flex-wrap:wrap;padding:.55rem .7rem;border-bottom:1px solid var(--line);font:600 .88rem monospace}
.cw-channel header span{color:var(--muted)}
.cw-contacts:not(:empty){container-type:inline-size;display:flex;flex-direction:column;gap:.4rem;margin:.5rem 0}
.cw-channel .cw-contacts:not(:empty){margin:.52rem .7rem .18rem}
.cw-contact{display:grid;grid-template-columns:minmax(0,1fr) max-content;gap:.25rem .55rem;align-items:center;font-size:.88rem;min-height:2.1rem}
.cw-contact+.cw-contact{border-top:1px solid var(--line);padding-top:.4rem}
.cw-contact .station-summary{display:flex;flex-wrap:wrap;gap:.22rem .5rem;align-items:center;min-width:0}
.cw-contact .profile{grid-column:1/-1;grid-row:2;display:flex;align-items:center;gap:.62rem;min-width:0;font-size:.86rem;line-height:1.4;overflow-wrap:anywhere;color:var(--text)}
.cw-contact .profile dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:.08rem .4rem;min-width:0;margin:0}
.cw-contact .profile dt,.cw-contact .profile dd{margin:0;padding:0;border:0;text-align:left;line-height:1.35}
.cw-contact .profile dt{color:var(--cyan);font-weight:600}
.cw-contact .photo-button{display:grid;flex:none;align-items:center;justify-items:center;border:0;padding:0;gap:.12rem;cursor:zoom-in;background:transparent;color:var(--muted);font-size:.69rem;line-height:1.1}
.cw-contact .portrait{display:block;width:clamp(4.5rem,21cqi,7.5rem);height:clamp(3.2rem,14.75cqi,5.25rem);object-fit:contain;border-radius:4px;background:var(--well)}
.cw-contact .photo-button:hover .portrait,.cw-contact .photo-button:focus-visible .portrait{outline:2px solid var(--cyan)}
#cw-photo-zoom{padding:.75rem;max-width:94vw;max-height:92vh;overflow:auto}
#cw-photo-zoom header{display:flex;align-items:center;justify-content:space-between;gap:1rem;margin:0 0 .65rem;color:var(--cyan);font-weight:600}
#cw-photo-zoom img{display:block;max-width:min(86vw,800px);max-height:72vh;width:auto;height:auto;object-fit:contain}
#cw-photo-zoom button{font-size:1.2rem;line-height:1;min-width:2.4rem;min-height:2.4rem}
@container (min-width:26rem){
 .cw-contact:has(.profile){grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr) max-content}
 .cw-contact:has(.portrait){grid-template-columns:minmax(0,.63fr) minmax(0,1.37fr) max-content}
 .cw-contact:has(.portrait) .place{flex-basis:100%}
 .cw-contact .profile{grid-column:2;grid-row:1;border-inline-start:1px solid var(--line);padding-inline-start:.62rem}
}
#cw-qrz-status{font-size:.77rem;line-height:1.45;color:var(--muted);margin:0 0 .4rem}
#cw-qrz-status a{color:var(--cyan);text-underline-offset:.18em}
.cw-contact .kind{color:var(--cyan);font:600 .8rem monospace;min-width:3ch}
.cw-contact .qrz-call{color:var(--mint);text-decoration:underline;text-underline-offset:.2em;font:700 1rem monospace;overflow-wrap:anywhere}
.cw-contact .place{display:inline-flex;align-items:center;gap:.35rem;color:var(--muted);overflow-wrap:anywhere}
.cw-contact .place img{width:21px;height:14px;image-rendering:pixelated}
.cw-contact .eqsl-inline{margin:0}
.cw-contact .qrz-link{margin-inline-start:auto;border:1px solid #599bc5;border-radius:6px;background:#193c58;color:#c5eaff;padding:.32rem .6rem;font-weight:600;text-decoration:none}
.cw-contact a:hover,.cw-contact a:focus-visible{color:white;outline:2px solid #69baff;outline-offset:2px}
.cw-channel-text{padding:.5rem .7rem;font:500 .97rem/1.45 monospace;overflow-wrap:anywhere;white-space:pre-wrap;min-height:5.5rem;max-height:14rem;overflow:auto;scrollbar-gutter:stable}
@media(min-width:901px){
 .live-panel .decoder-pane{position:sticky;top:.5rem;align-self:start;max-height:calc(100vh - 1rem);overflow:auto}
 .live-panel:not([data-spot-open]) .receiver-right{position:sticky;top:.5rem}
}
.live-panel[data-cw] .cw-transcript{min-height:22rem;max-height:34rem}
@media(max-width:900px){.live-panel[data-cw] .cw-transcript{min-height:12rem;max-height:24rem}}
[hidden]{display:none!important}
@media(max-width:900px){.live-panel{grid-template-columns:minmax(0,1fr)}}
@media(max-width:480px){.decoder-pane .scroll{max-height:22rem}.decoder-pane table{min-width:430px}.panel-title time{font-size:.74rem}}
.ft8-worked-call{color:#ff8585;font-weight:700}.worked-today{display:inline-block;margin-inline-start:.5rem;color:#ffd69c;font-size:.75rem;text-decoration:underline}.worked-today[hidden]{display:none}
.vfo-readout{background:#070e16;border:1px solid #2b4357;border-radius:12px;padding:clamp(.65rem,2vw,1.35rem);margin-bottom:1rem}
.vfo-readout .caption{display:none}
.vfo-readout .radio-indicators{margin:0 0 .85rem}
.vfo-readout .radio-indicators button{background:#20384b;border-color:#476477}
.vfo-readout .frequency-line{background:transparent;padding:0}
.vfo-heading{display:flex;justify-content:space-between;align-items:center;width:100%}
#vfo-wheel{color:var(--cyan);font:700 .85rem ui-monospace,monospace;white-space:nowrap}
#vfo [data-vfo-step]{display:inline-block;letter-spacing:normal;line-height:1.04}
#vfo:not([data-tx]) [data-vfo-step]:hover{color:white;background:#166abb;border-radius:.08em;box-shadow:inset 0 -.045em var(--cyan)}
#vfo-rxtx{color:#84eed5;font-weight:700}
#vfo-rxtx[data-tx]{color:#ff7580}
.radio-indicators #antenna-menu-open[data-state=on]{background:#184e7b;border-color:#65aaff}
.radio-indicators #antenna-menu-open[data-state=good]{background:#175739;border-color:#65d798}
.radio-indicators #antenna-menu-open[data-state=high]{background:#862e3d;border-color:#ff8c9a}
#antenna-swr{font-size:.77rem}

.vfo-readout #vfo{font-size:clamp(2rem,8vw,6rem);letter-spacing:-.075em;color:#e3faff}
.vfo-readout #vfo[data-tx]{color:#ff7580}
.vfo-readout .meter{align-items:flex-end;gap:.45rem}
.vfo-meter{flex:1;min-width:0;max-width:550px}
.meter-labels{display:flex;justify-content:space-between;gap:2px;color:#bad2e2;font:clamp(.51rem,1.3vw,.78rem) ui-monospace,monospace;margin-bottom:.3rem}
.vfo-readout .meter-track{width:100%;height:12px;position:relative;border-radius:2px}
.vfo-readout .meter-track::after{content:"";position:absolute;inset:0;pointer-events:none;background:repeating-linear-gradient(90deg,transparent 0 8px,#070e16 8px 10px)}
@media(min-width:901px){
 .live-panel[data-cw][data-spot-open] .radio-card,
 .live-panel[data-cw][data-spot-open] .plots{padding:.65rem;margin-bottom:.5rem}
 .live-panel[data-cw][data-spot-open] .vfo-readout{padding:.7rem;margin-bottom:.55rem}
 .live-panel[data-cw][data-spot-open] .vfo-readout #vfo{font-size:clamp(2.4rem,5vw,4.4rem)}
 .live-panel[data-cw][data-spot-open] .vfo-readout .radio-indicators{margin-bottom:.35rem;gap:.35rem}
 .live-panel[data-cw][data-spot-open] .receiver-controls{gap:.35rem;margin-bottom:.45rem}
 .live-panel[data-cw][data-spot-open] #tune{margin-top:.4rem}
 .live-panel[data-cw][data-spot-open] .receiver-stack>.rf-panel:not([open]){padding:.45rem .7rem;margin:.5rem 0}
 .live-panel[data-cw][data-spot-open] .receiver-stack>.ft8-heading{margin:.5rem 0}
 .live-panel[data-cw][data-spot-open] .plot-controls{margin-bottom:.3rem;gap:.35rem}
 .live-panel[data-cw][data-spot-open] #spectrum{max-height:80px}
 .live-panel[data-cw][data-spot-open] #waterfall{max-height:130px}
 .live-panel[data-cw][data-spot-open] #rbn-home:empty{display:none}
 .live-panel[data-cw][data-spot-open] .receiver-stack:has(>#dx-cluster:not([open])):has(>#rf-panel:not([open]))>.rf-panel:not([open]){display:inline-block;width:calc(50% - .4rem);box-sizing:border-box}
 .live-panel[data-cw][data-spot-open] .receiver-stack button,
 .live-panel[data-cw][data-spot-open] .receiver-stack select{font-size:.8rem;padding:.3rem .5rem}
 .live-panel[data-cw][data-spot-open] .receiver-stack #vfo{padding:0}
 .live-panel[data-cw][data-spot-open] .vfo-readout .frequency-line{margin:.25rem 0}
 .live-panel[data-cw][data-spot-open] .vfo-readout .meter{margin:.25rem 0}
 .live-panel[data-cw][data-spot-open] .plot-controls{font-size:.8rem}
 .live-panel[data-cw][data-spot-open] .plots{margin-top:.35rem}
}
@media(min-width:901px) and (max-height:800px){
 .live-panel[data-cw][data-spot-open] .vfo-readout #vfo{font-size:clamp(2.4rem,4vw,3.8rem)}
 .live-panel[data-cw][data-spot-open] #spectrum{max-height:55px}
 .live-panel[data-cw][data-spot-open] #waterfall{max-height:100px}
 .live-panel[data-cw][data-spot-open] #rbn-cw-slot #rbn-spots{max-height:13rem}
}
#controller-standby{position:fixed;inset:0;z-index:2147483647;background:#080f17;color:#e5f5ff;display:grid;place-content:center;text-align:center;gap:18px}#controller-standby[hidden]{display:none}#controller-on{font-size:22px;background:#176649;color:white;padding:14px 40px}
.panel-title{display:grid!important;grid-template-columns:1fr;gap:.65rem!important;padding:1rem!important}.panel-title .title-row,.panel-title .title-meta{display:flex;align-items:center;justify-content:space-between;gap:.7rem}.panel-title h1{margin:0!important;font-size:clamp(1rem,2.4vw,1.3rem)!important;line-height:1.3}.panel-title .title-nav{display:flex;flex-wrap:wrap;gap:.5rem}.panel-title .title-nav>*{display:inline-flex;align-items:center;justify-content:center;min-height:40px;padding:.5rem .75rem;box-sizing:border-box;text-decoration:none}.panel-title #controller-off{margin-left:auto;background:#a3273d;color:#fff;border:1px solid #ff7b8c;white-space:nowrap;font-weight:700;min-height:40px}.panel-title .title-meta time{margin:0;font: .85rem monospace;text-align:right}.panel-title .title-meta select{max-width:45%;min-height:36px}@media(max-width:480px){.panel-title .title-nav>*{flex:1 1 43%}.panel-title .title-meta time{font-size:.72rem}}
.panel-title .title-nav>a.button{background:#172d40;border:1px solid #41627a;border-radius:8px;color:#edf4fa}.panel-title .title-nav>a.button:hover{background:#284b69}.language-picker{position:relative;display:flex;align-items:center}.panel-title .language-picker select{max-width:none;padding-left:2.4rem;min-height:40px}.language-flag{position:absolute;left:.7rem;width:23px;height:15px;pointer-events:none;border:1px solid #ffffff50;box-shadow:0 1px 3px #0005}.language-flag[data-lang=it]{background:linear-gradient(90deg,#159447 0 33.33%,#fff 33.33% 66.66%,#ce2b37 66.66%)}.language-flag[data-lang=fr]{background:linear-gradient(90deg,#0055a4 0 33.33%,#fff 33.33% 66.66%,#ef4135 66.66%)}.language-flag[data-lang=de]{background:linear-gradient(#111 0 33.33%,#dd2020 33.33% 66.66%,#ffce00 66.66%)}.language-flag[data-lang=es]{background:linear-gradient(#aa151b 0 25%,#f1bf00 25% 75%,#aa151b 75%)}.language-flag[data-lang=en]{background:linear-gradient(90deg,transparent 42%,#c8102e 42% 58%,transparent 58%),linear-gradient(transparent 37%,#c8102e 37% 63%,transparent 63%),linear-gradient(90deg,transparent 35%,white 35% 65%,transparent 65%),linear-gradient(transparent 29%,white 29% 71%,transparent 71%),linear-gradient(33deg,transparent 42%,white 42% 58%,transparent 58%),linear-gradient(-33deg,transparent 42%,white 42% 58%,transparent 58%),#012169}
#rbn-tune-state{padding:.5rem .7rem;border-radius:6px;border:1px solid currentColor;font-weight:600}#rbn-tune-state[data-state=wait]{color:#ffd077;background:#523d1b}#rbn-tune-state[data-state=ok]{color:#9ff4b3;background:#174d3c}#rbn-tune-state[data-state=error]{color:#ffabb2;background:#752c39}#rbn-afc-state{font-size:.85rem;color:#91cadc;margin:.35rem 0}
#rows td:has(.eqsl-badge){position:relative;padding-right:4.8rem}.eqsl-badge{display:inline-block;position:absolute;right:.45rem;top:50%;transform:translateY(-50%);border:1px solid #65d798;border-radius:4px;background:#174d3c;color:#a6f1dc;padding:.1rem .35rem;font-size:.78rem;white-space:nowrap}
.eqsl-badge.eqsl-inline{position:static;transform:none;margin-left:.4rem}#cw-eqsl-calls>span,#sstv-eqsl-calls>span{display:inline-block;margin:.3rem .6rem .3rem 0;color:#a6f1dc}

/* RBN reception reports. The frequency is the only tuning control. */
#dx-rbn{container:rbn / inline-size;min-width:0}
#dx-rbn [hidden]{display:none!important}
.rn-tools,.rn-filters,.rn-head,.rn-turn,.rn-legend,#rn-footer{display:flex;align-items:center;gap:.45rem;flex-wrap:wrap}
.rn-tools{margin:.3rem 0}
.rn-filters label{display:flex;gap:.3rem;align-items:center;font-size:.81rem;color:#afd1e5}
#dx-rbn :is(.rn-tools,.rn-filters,.rn-turn,#rn-footer) button,.rn-filters select{padding:.42rem .6rem;font-size:.84rem;min-height:2.1rem}
.rn-filters select{max-width:9rem}
#dx-rbn :is(.rn-tools,.rn-filters) button[aria-pressed=true]{background:#176ab4;color:white;border-color:#65c3ff}
#dx-rbn .rn-tools button{font-weight:600}
.rn-head{justify-content:space-between;gap:.12rem .45rem;margin:.4rem 0 .18rem;border-top:1px solid #28465b;padding-top:.32rem;font-size:.92rem}
#dx-rbn #rbn-tune-state{margin:.22rem 0;padding:.22rem .5rem;line-height:1.25;font-size:.8rem}
.rn-head strong{color:#8bf6d1}
#rbn-spots .rn-row .rn-more:disabled{opacity:1;color:#bad7eb;background:transparent;border-color:transparent}
#dx-rbn .rn-tools{margin-top:.25rem}
#dx-rbn .rn-tools button,#dx-rbn .rn-filters select{cursor:pointer}.rn-head small{color:#bad7eb}
#rn-body{display:grid;grid-template-columns: minmax(0,1fr);gap:.8rem}
#rn-body.mapped{grid-template-columns:minmax(18rem,36%) minmax(0,1fr)}
#rn-world{background:#0b1722;border-radius:12px;border:1px solid #305067;text-align:center;padding:.5rem}
#rn-disc{display:block;width:min(100%,52vh);height:auto;margin:auto;aspect-ratio:1;cursor:grab;touch-action:none;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}
#rn-disc.dragging{cursor:grabbing}
#rn-disc:focus-visible{outline:2px solid #65c3ff;outline-offset:2px}
.rn-turn,.rn-legend{justify-content:center;gap:.65rem;margin:.5rem 0}
.rn-turn{gap:.3rem}
#dx-rbn .rn-turn button{padding:.35rem .45rem;min-width:2.1rem;touch-action:manipulation}
#dx-rbn .rn-turn button:disabled{opacity:.5;cursor:default}
#rn-zoom{min-width:2.6rem;color:#70e1ff;font-size:.86rem;font-variant-numeric:tabular-nums}
.rn-legend,#rn-note,#rn-help,#rn-footer{color:#a7c7da;font-size:.79rem;line-height:1.4}
#rn-help{margin:.28rem 0 .1rem;font-size:.74rem}
.rn-legend span{color:#fff1bd}
.rn-list{min-width:0;container:reports / inline-size;--columns:2.9rem minmax(0,1fr) 6.1rem minmax(0,1.1fr) 4.55rem 4.6rem}
#dx-rbn #rbn-spots{display:block;max-height:23rem;overflow:auto;scrollbar-gutter:stable;scrollbar-width:thin}
#spot-full-dialog #dx-rbn #rbn-spots{max-height:max(14rem,calc(100dvh - 25rem))}
.rn-cols,#rbn-spots .rn-row{display:grid;align-items:center;gap:.28rem;grid-template-columns:var(--columns);padding:.14rem .42rem}
.rn-cols{font:600 .72rem system-ui;color:#98c4de;padding-right:1rem}
.rn-cols span:nth-last-child(-n+2){text-align:center}
#rbn-spots .rn-row{background:#0b1722;border:1px solid #2a4558;border-radius:6px;margin:.13rem 0;font: .85rem ui-monospace,monospace}
#rbn-spots .rn-row:has(button[aria-pressed=true]){border-color:#65c3ff}
#rbn-spots .rn-row button{display:block;padding:.1rem;min-height:2.4rem;line-height:1.16;text-align:center;font-size:inherit;color:#b5efff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#rbn-spots .rn-row .rn-tune{color:#9df6d6;background:transparent;border-color:transparent;text-align:left}
#rbn-spots .rn-row button.rn-tune:hover{border-color:#65c3ff}
#rbn-spots .rn-row .rn-tune:disabled{opacity:1;color:#c0d8ec}
.rn-call{display:grid;grid-template-columns:minmax(0,1fr);gap:.04rem;min-width:0}
.rn-call b,.rn-call small,.rn-row time{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rn-call b{font-size:.92rem;color:#f1f8fe}
.rn-call img{width:1.28rem;height:.85rem;vertical-align:-1px;margin-right:.4rem;object-fit:contain}
.rn-call small,.rn-row time,.rn-tune small,.rn-row button small{color:#abccdf;font: .75rem system-ui;display:block}
.rn-call small{display:flex;align-items:center}.rn-call i{font-style:normal;text-overflow:ellipsis;overflow:hidden}
.rn-call em{font-size:.66rem;color:#8ce5c5;margin-left:.35rem}
.rn-db{font:600 .9rem ui-monospace,monospace;text-align:center;white-space:nowrap}
.rn-row time small{display:block;color:#89aabf;font:.72rem system-ui;margin-top:.12rem}
.rn-db small{font:500 .76rem system-ui;display:block;margin:0 auto;color:#d4e5f4}
.rn-db i{display:block;margin:.1rem auto 0;background:linear-gradient(to right,currentColor var(--snr),#2c4151 var(--snr));width:80%;height:3px;border-radius:4px}
.rn-weak{color:#ffba62}.rn-mid{color:#55ceff}.rn-good{color:#6af1ae}
#rn-footer{justify-content:space-between;margin-top:.35rem}
#dx-rbn #rn-footer button{font-size:1.1rem;min-width:2.9rem}
#rbn-status{margin:.45rem 0;color:#ffce90;font-size:.85rem}
@container rbn (max-width:970px){#rn-body.mapped{grid-template-columns:minmax(0,1fr)}#rn-disc{max-width:22rem}}
@container reports (max-width:660px){
.rn-cols,#rbn-spots .rn-row{--columns:2.6rem minmax(0,1fr) 5.25rem minmax(0,1.16fr) 4rem 3.85rem;column-gap:.22rem;padding-left:.3rem}
.rn-cols{font-size:.68rem}
#rbn-spots .rn-row{padding-right:.3rem;font-size:.82rem}
.rn-call b,.rn-db{font-size:.83rem}
.rn-call img{margin-right:.22rem;width:1rem}
.rn-row button small,.rn-call small,.rn-db small{font-size:.71rem}
}
@container reports (max-width:495px){
.rn-cols{display:none}
#rbn-spots .rn-row{grid-template-columns:minmax(0,1fr) minmax(0,1fr) 4.1rem;gap:.08rem .3rem;padding:.22rem .36rem}
.rn-row time{grid-area:2/1}.rn-row .rn-call:first-of-type{grid-area:1/1}
.rn-row .rn-call:nth-of-type(2){grid-area:1/2}
#rbn-spots .rn-row .rn-tune{grid-area:2/1/3/3;width:calc(100% - 3rem);margin-left:3rem;display:flex;align-items:center;justify-content:space-evenly;flex-wrap:wrap;column-gap:.25rem}
#rbn-spots .rn-row button{min-height:2.15rem}
.rn-db{grid-area:1/3}.rn-row .rn-more{grid-area:2/3}
.rn-call b::before{content:attr(data-role) ' ';color:#8bc2df;font: .66rem system-ui}
}
@container rbn (max-width:460px){
#dx-rbn :is(.rn-tools,.rn-filters) button,.rn-filters select,.rn-filters label{padding:.22rem;font-size:.75rem}
.rn-filters,.rn-tools{gap:.23rem}
}
</style><div id="controller-standby" hidden><h1>IC-7300 DYE Controller</h1><p>Controller in standby · Radio accesa</p><button id="controller-on">⏻ ON</button><output id="controller-status"></output></div><main><header class="panel-title"><div class="title-row"><h1>IC-7300 DYE-Controller V1.0</h1><button id="controller-off" type="button">⏻ OFF</button></div><div class="title-meta">
<div class="language-picker"><span id="language-flag" class="language-flag" data-lang="it" aria-hidden="true"></span><select id="panel-language" aria-label="Lingua">
<option value="it">Italiano</option><option value="en">English</option><option value="fr">Français</option>
<option value="de">Deutsch</option><option value="es">Español</option></select></div><time id="utc"></time></div><nav class="title-nav" aria-label="Funzioni controller"><button id="radio-tools-open" type="button">VFO / MEM / SWR</button><button id="dx-open" type="button">DX Cluster</button><a class="button" href="/mini-log">Mini-log</a><a class="button" id="wifi-panel-link" href="https://127.0.0.1:8443/">Wi-Fi</a><a class="button" id="qrz-panel-link" referrerpolicy="no-referrer">QRZ</a><a class="button" id="updates-open" href="/updates">↑ Aggiornamenti / Updates</a></nav></header>
<section class="live-panel" aria-label="Pannello ricevitore"><div class="receiver-stack"><div class="radio-card"><div class="radio-display" aria-label="Pannello radio">
<div class="vfo-readout"><div class="radio-indicators"><span class="caption">Modo</span><button type="button" id="mode" aria-label="Seleziona modo">—</button><span class="caption">Filtro</span><button type="button" id="filter" aria-label="Seleziona filtro">—</button><button type="button" id="band-open">Banda</button><button type="button" id="rbn-open" aria-pressed="false">RBN</button><button type="button" id="antenna-menu-open">TUNER</button><small id="antenna-swr" class="muted"></small></div>
<div class="frequency-line"><div class="vfo-heading"><span id="vfo-detail">VFO A · MHz</span><span id="vfo-wheel" aria-hidden="true"></span><span id="vfo-rxtx">RX</span></div><button type="button" class="vfo-button" id="vfo" aria-label="Apri selettore bande">—</button></div>
<div class="meter"><span id="meter-text">—</span><div class="vfo-meter"><div class="meter-labels" aria-hidden="true"><span>S</span><span>1</span><span>3</span><span>5</span><span>7</span><span>9</span><span>+20</span><span>+40</span><span>+60 dB</span></div><div class="meter-track"><span id="meter-level"></span></div></div></div></div>
<div class="receiver-controls">
<div class="vfo-controls"><button type="button" id="vfo-down" aria-label="Diminuisci frequenza">−</button>
<label for="vfo-step">Passo</label><select id="vfo-step">
<option value="1">1 Hz</option><option value="10">10 Hz</option><option value="100">100 Hz</option>
<option value="1000" selected>1 kHz</option><option value="10000">10 kHz</option><option value="100000">100 kHz</option>
</select><button type="button" id="vfo-up" aria-label="Aumenta frequenza">+</button></div>
<div class="rx-controls" aria-label="Controlli ricevitore">
<button type="button" id="rx-att" data-rx="ATT" aria-pressed="false">ATT</button>
<button type="button" id="rx-preamp" data-rx="PREAMP" aria-pressed="false">PRE</button>
<button type="button" id="rx-nb" data-rx="NB" aria-pressed="false">NB</button>
<button type="button" id="rx-nr" data-rx="NR" aria-pressed="false">NR</button>
</div>
<label class="rf-power">Potenza RF <input id="rf-power" type="range" min="0" max="100" step="1" disabled>
<output id="rf-power-value" for="rf-power">—</output></label>
</div>
<div class="display-footer"><span id="ft8-display"></span><small id="radio"></small>
<button type="button" id="data-mod-open" disabled>DATA MOD</button>
<button type="button" id="civ-open">Impostazioni CI-V</button></div></div>
<form id="tune"><input id="mhz" type="number" step="0.000001" min="0.03" max="74.8" required aria-label="Frequenza in MHz" placeholder="MHz">
<button>Sintonizza</button><button type="button" id="ft8" hidden>14.074 MHz · FT8</button>
<button type="button" id="rtty-preset" hidden></button></form><p id="feedback" role="status"></p></div>
<div id="dx-home"><details class="rf-panel spot-panel" id="dx-cluster"><summary>DX Cluster</summary><div class="spot-actions"><button type="button" data-spot-swap aria-pressed="false" aria-label="Scambia DX Cluster e spettro audio">⇄ Swap</button><button type="button" data-spot-full aria-label="DX Cluster a tutto schermo">Full</button></div>
<form id="dx-source-form" class="dx-controls">
<label>Sorgente <select id="dx-source">
<option value="auto">G6NHU-2 / EA4RCH-5</option><option value="summit">DX Summit</option><option value="manual">Manuale</option>
</select></label>
<span id="dx-manual" hidden>
<label>Host <input id="dx-host" type="text" maxlength="253" placeholder="dxspider.co.uk" autocomplete="off"></label>
<label>Porta <input id="dx-port" type="number" min="1" max="65535" value="7300"></label>
</span><button id="dx-connect" type="button">Connetti</button></form>
<div class="dx-controls"><label>Banda <select id="dx-band"><option value="">Tutte</option></select></label>
<label>Modo <select id="dx-mode"><option value="">Tutti</option></select></label>
<label>Storico <select id="dx-history"><option value="5">5 min</option><option value="10">10 min</option><option value="15" selected>15 min</option><option value="30">30 min</option><option value="60">1 h</option><option value="180">3 h</option><option value="360">6 h</option></select></label>
<span id="dx-status" role="status"></span></div>
<p id="dx-feedback" role="status"></p><div class="scroll"><table>
<thead><tr><th>UTC</th><th>DX</th><th>MHz</th><th>Modo</th><th>Spotter</th><th>Commento</th></tr></thead>
<tbody id="dx-rows"></tbody></table></div><p id="dx-mode-note" hidden>* Modo stimato dalla frequenza</p></details></div>
<div id="rbn-home"><button type="button" class="rf-panel" id="rbn-home-link" hidden>▾ RBN ufficiale · Aperto</button><details class="rf-panel spot-panel" id="dx-rbn"><summary>RBN ufficiale</summary><div class="spot-actions"><button type="button" data-spot-swap aria-pressed="false" aria-label="Scambia RBN e spettro audio">⇄ Swap</button><button type="button" data-spot-full aria-label="RBN a tutto schermo">Full</button></div>
<div class="rn-tools"><button type="button" id="rbn-list" aria-pressed="true">Spot</button><button type="button" id="rbn-map" aria-pressed="false">Mappamondo</button><button type="button" id="rbn-mine" aria-pressed="false">Chi mi riceve?</button><button type="button" id="rbn-back" hidden>← Tutti gli spot</button></div>
<div class="rn-filters">
<label>Banda <select id="rbn-band"><option value="">Tutte</option></select></label>
<label>WPM <select id="rbn-speed"><option value="">Tutte</option></select></label>
<label>TX <select id="rbn-region"><option>Global</option><option>ITA</option><option>EUR</option><option>USA</option><option>EST</option><option>ASIA</option></select></label>
<label>Paese RX <select id="rbn-country"><option value="">Tutti</option></select></label>
<label>SNR <select id="rbn-min"><option value="">Tutti</option></select></label>
<label>Ordina <select id="rbn-sort"><option value="freq">MHz</option><option value="utc" selected>UTC</option><option value="wpm">WPM</option><option value="snr">SNR</option><option value="rx">RX</option></select></label>
<button type="button" id="rbn-direction" aria-label="Ordine decrescente. Inverti ordine">↓</button>
<button type="button" id="rbn-only-mc" aria-pressed="false">Solo MC</button>
<button type="button" id="rbn-only-eqsl" aria-pressed="false">Solo eQSL</button>
</div>
<div class="rn-head"><strong id="rbn-scope"></strong><small id="rbn-counts"></small></div>
<p id="rbn-status" role="status" hidden></p><p id="rbn-tune-state" role="status" hidden></p>
<div id="rn-body">
<div id="rn-world" hidden>
<canvas id="rn-disc" width="880" height="880" tabindex="0" role="img" aria-label="Mappamondo RBN" aria-describedby="rn-note"></canvas>
<div class="rn-turn"><button type="button" id="rn-west" aria-label="Ovest">←</button><button type="button" id="rn-out" disabled>−</button><button type="button" id="rn-center">Centra</button><button type="button" id="rn-in">+</button><button type="button" id="rn-east" aria-label="Est">→</button><output id="rn-zoom">1×</output></div>
<div class="rn-legend"><span>▲ TX</span> <b class="rn-weak">● &lt;10</b> <b class="rn-mid">● 10–19</b> <b class="rn-good">● ≥20 dB</b></div>
<small id="rn-note"></small>
</div>
<div class="rn-list"><div class="rn-cols" aria-hidden="true"><span>UTC</span><span>TX</span><span>MHz · WPM</span><span>RX</span><span>SNR · ΔS</span><span id="rn-last">RX / Paesi</span></div>
<div id="rbn-spots"></div>
<div id="rn-footer"><button id="rn-prev" type="button" aria-label="Precedenti">‹</button><small id="rn-page"></small><button id="rn-next" type="button" aria-label="Successivi">›</button></div></div></div>
<div id="rn-help"></div><p id="rbn-afc-state" role="status"></p>
</details></div>
<details class="rf-panel" id="rf-panel"><summary>Panorama RF · IC-7300</summary>
<p id="rf-status" role="status">Attesa dati CI-V</p>
<p id="rf-tune-status" role="status">Clicca sul panorama RF per sintonizzare il VFO.</p>
<canvas id="rf-spectrum" width="640" height="100" aria-label="Spettro RF della radio"></canvas>
<canvas id="rf-waterfall" width="640" height="220" aria-label="Waterfall RF della radio"></canvas>
<div class="scale" id="rf-scale"><span>—</span><span>—</span><span>—</span></div></details>
<div id="left-spot-slot" class="spot-slot"></div><div id="audio-pane" class="audio-pane"><div class="ft8-heading"><h2 id="rx-heading">Spettro audio RX</h2>
<div class="ft8-identity" id="ft8-identity" hidden>
<label>Nominativo <input id="ft8-mycall" form="ft8-tx-form" maxlength="11" autocomplete="off" autocapitalize="characters" spellcheck="false" required></label>
<button type="button" id="ft8-config-open">Locator FT8</button>
<small id="ft8-mycall-status" role="status"></small></div></div><div class="plots">
<details id="ft8-tx-panel" hidden><summary id="ft8-tx-title">FT8 TX</summary>
<form id="ft8-tx-form">
<div class="plot-controls">
<label>Corrispondente <input id="ft8-othercall" maxlength="11" autocomplete="off"></label><a id="ft8-worked-warning" class="worked-today" hidden></a>
<label>Rapporto dB <input id="ft8-report" type="number" min="-50" max="49" step="1"></label>
<button type="submit">Genera messaggi</button></div>
<small id="ft8-report-source" role="status"></small>
<details id="ft8-tx-settings"><summary>Impostazioni TX</summary>
<div class="plot-controls">
<button id="ft8-tx-enable" type="button" aria-pressed="false">Abilita TX RF</button>
<small id="ft8-tx-guide">Attiva il TX RF per abilitare Avvia TX.</small></div>
<div class="plot-controls">
<label>Tono TX (Hz) <input id="ft8-tx-tone" type="number" min="300" max="2500" step="1" value="1500" readonly required></label>
<label><input id="ft8-follow-tone" type="checkbox" checked> Segui tono del CQ</label>
<label>Slot UTC <select id="ft8-tx-parity"><option value="even">00 / 30</option><option value="odd">15 / 45</option></select></label></div>
<small id="ft8-tone-note">Seleziona un CQ per acquisire il suo tono audio.</small>
<div class="controls"><button type="button" id="ft8-tone-suggest">Suggerisci tono libero</button>
<button type="button" id="ft8-tone-apply" hidden>Usa tono</button>
<small id="ft8-tone-suggestion" role="status"></small></div>
<label><input id="ft8-auto-tx" type="checkbox" checked> TX sequenza auto</label>
<label><input id="ft8-repeat" type="checkbox" checked> Ripeti senza risposta (max 3 invii)</label>
<label><input id="ft8-auto-qso" type="checkbox" checked> Avanza QSO dalle decodifiche</label>
<label><input id="ft8-auto-log" type="checkbox" checked> Log auto</label>
</details>
<details id="ft8-auto-panel"><summary>Automazione FT8</summary>
<div class="controls"><label><input id="fa-cq" type="checkbox" checked> Auto CQ</label><label><input id="fa-hunt" type="checkbox"> Hunt CQ</label>
<label>Max CQ <input id="fa-max" type="number" min="1" max="50" value="10"></label><label>Retry <input id="fa-retry" type="number" min="1" max="20" value="3"></label></div>
<div class="controls"><button type="button" id="fa-configure">Salva impostazioni</button><button type="button" id="fa-simulate">Simula QSO</button><button type="button" id="fa-start">Avvia Auto CQ</button><button type="button" id="fa-stop">Annulla TX</button></div>
<p id="fa-status"></p><p id="fa-queue"></p><pre id="fa-chat" style="white-space:pre-wrap;max-height:14rem;overflow:auto"></pre>
<small id="fa-result"></small></details><select id="ft8-tx-message" hidden aria-label="Messaggio FT8"></select>
<div id="ft8-qso-layout"><div id="ft8-tx-choices" role="group" aria-label="Messaggi FT8"></div>
<section id="ft8-qso-chat" aria-labelledby="ft8-chat-title">
<h3 id="ft8-chat-title">Conversazione QSO</h3>
<p id="ft8-chat-empty">Seleziona un CQ o avvia una risposta FT8.</p>
<div id="ft8-chat-rows" role="log" aria-live="polite"></div></section></div>
<div class="plot-controls">
<button type="button" id="ft8-tx-wav" disabled>Scarica WAV</button>
<button type="button" id="ft8-tx-send" disabled>TX RF spento</button>
<button type="button" id="ft8-tx-stop" disabled>Annulla TX</button>
<button type="button" id="ft8-log-open">Registra QSO</button>
<a href="/mini-log">Mini-log</a><a href="/ft8-log.adi" download>Scarica log .adi</a></div>
</form><p id="ft8-qso-status" role="status"></p><small id="ft8-auto-log-status" role="status"></small>
<p id="ft8-tx-note"></p><p id="ft8-tx-next-slot" role="status" hidden></p><small id="ft8-tx-result" role="status"></small></details><details id="msk-tx-panel" hidden><summary>MSK144 TX</summary>
<div class="controls">
<label>Corrispondente <input id="msk-other" maxlength="11" size="11"></label>
<label>Rapporto dB <input id="msk-report" type="number" min="-50" max="49" value="0"></label>
<button id="msk-generate" type="button">Genera messaggi</button></div>
<div class="controls">
<label>Messaggio <select id="msk-message"></select></label>
<label>Periodo T/R <select id="msk-period"><option value="15">15 s</option><option value="30">30 s</option></select></label>
<label>Turno UTC <select id="msk-parity"></select></label></div>
<div class="controls"><label><input id="msk-auto" type="checkbox" checked> Avanza QSO</label>
<label><input id="msk-retry" type="checkbox" checked> Ripeti</label><label>Invii <input id="msk-max" type="number" min="1" max="20" value="3"></label><label>Watchdog (s) <input id="msk-watchdog" type="number" min="60" max="1800" value="600"></label><label><input id="msk-first" type="checkbox" checked> Call First</label><label><input id="msk-log-auto" type="checkbox" checked> Log auto</label></div>
<pre id="msk-chat" style="white-space:pre-wrap"></pre>
<div class="controls"><button id="msk-wav" type="button">Scarica WAV</button>
<button id="msk-simulate" type="button">Simula QSO</button>
<button id="msk-arm" type="button">Abilita TX RF</button>
<button id="msk-send" type="button" disabled>Avvia TX</button>
<button id="msk-stop" type="button" disabled>Annulla TX</button></div>
<p id="msk-tx-state" role="status"></p><small id="msk-tx-result" role="status"></small></details>
<div class="plot-controls">
<button type="button" id="audio-live" aria-pressed="false">Ascolta audio RX</button>
<label for="audio-volume">Volume</label><input id="audio-volume" type="range" min="0" max="100" value="60">
<small id="audio-live-status" role="status"></small></div>
<div class="plot-controls"><label for="plot-level">Livello grafico</label>
<input id="plot-level" type="range" min="-36" max="12" step="1" value="-8">
<output id="plot-level-value" for="plot-level">−8 dB</output><small id="pcm-level"></small></div>
<div class="plot-controls" id="cw-center" hidden style="display:none">
<label for="cw-pitch">Tono CW</label><select id="cw-pitch"><option value="500">500 Hz</option><option value="550">550 Hz</option><option value="600" selected>600 Hz</option><option value="650">650 Hz</option><option value="700">700 Hz</option><option value="750">750 Hz</option><option value="800">800 Hz</option><option value="850">850 Hz</option><option value="900">900 Hz</option></select>
<label for="cw-side">Lato CW</label><output id="cw-side">—</output> <button type="button" id="cw-reverse">CW-R</button>
<button type="button" id="cw-auto" aria-pressed="false">AFC OFF</button>
<small id="cw-standard-hint">Clicca sul picco per portarlo sulla linea gialla.</small>
<small id="cw-center-status" role="status"></small></div>
<div class="plot-controls" id="cw-skimmer-controls" hidden><button type="button" id="cw-skimmer-pick1" aria-pressed="false">CW1</button><button type="button" id="cw-skimmer-pick2" aria-pressed="false">CW2</button><button type="button" id="cw-skimmer-auto" aria-pressed="true">Auto</button><small id="cw-skimmer-pick-status" role="status"></small></div>
<div class="plot-controls" id="rtty-center" hidden>
<label for="rtty-profile">Baud / Shift</label><select id="rtty-profile">
<option value="AUTO">Auto baud</option><option value="45/170">45.45 / 170</option>
<option value="50/170">50 / 170</option><option value="50/450">50 / 450</option>
<option value="75/170">75 / 170</option><option value="75/850">75 / 850</option></select>
<button type="button" id="rtty-afc" aria-pressed="false">AFC</button><small id="rtty-afc-offset"></small>
<small>Clicca a metà tra le due tracce del segnale per centrare Mark e Space.</small>
<small id="rtty-center-status" role="status"></small></div>
<div class="audio-plot"><canvas id="spectrum" width="640" height="85" aria-label="Spettro audio RX in tempo reale"></canvas>
<div class="waterfall-wrap"><canvas id="waterfall" width="640" height="140" aria-label="Waterfall RX, righe nuove in alto"></canvas>
<span id="ft8-tone-preview" aria-hidden="true" hidden></span><span id="ft8-tx-marker" aria-hidden="true" hidden></span><span id="ft8-rx-marker" aria-hidden="true" hidden></span></div>
<span id="rtty-mark" class="rtty-marker" aria-hidden="true" hidden><span>M</span></span>
<span id="rtty-space" class="rtty-marker" aria-hidden="true" hidden><span>S</span></span><div id="cw-skimmer-markers" aria-hidden="true" hidden></div></div>
<div class="scale" id="audio-scale"><span>0 Hz</span><span>750</span><span>1500</span><span>2250</span><span>3000 Hz</span></div>
<section id="rpr-results" hidden><h2>RPR RX</h2><p role="status">Ascolto USB · modem RPR necessario per decodificare</p></section>
<section id="aprs-results" hidden><h2>APRS RX</h2>
<p id="aprs-status" role="status"></p><div style="overflow:auto;max-height:24em">
<table><thead><tr><th>UTC</th><th>Nominativo</th><th>Destinazione / percorso</th><th>Posizione</th><th>Pacchetto</th></tr></thead><tbody id="aprs-rows"></tbody></table>
</div></section>
<section id="js8-results" hidden><h2>JS8Call RX</h2><label>Velocità <select id="js8-speed"><option value="Slow">Slow · 30 s</option><option value="Normal">Normal · 15 s</option><option value="Fast">Fast · 10 s</option><option value="Turbo">Turbo · 6 s</option><option value="MULTI">MULTI</option></select></label> <button id="js8-cq" type="button" aria-pressed="false">Solo CQ</button><p id="js8-status" role="status"></p>
<div class="scroll"><table><thead><tr><th>UTC</th><th>Nominativo</th><th>dB</th><th>Hz</th><th>Velocità</th><th>Messaggio</th></tr></thead>
<tbody id="js8-rows"></tbody></table></div>
<label>Conversazioni <select id="js8-chat-peers"><option value="">Scegli un nominativo</option></select></label>
<label>Gateway <select id="js8-gateway"><option value="">Scegli un modello</option><option value="grid">APRS-IS · GRID</option><option value="cmd">APRS-IS · CMD</option><option value="sota">SOTA · APRS2SOTA</option></select></label>
</section>
<dialog id="js8-chat" aria-labelledby="js8-chat-title">
 <div class="globe-title"><h2 id="js8-chat-title">Chat JS8Call</h2><button id="js8-chat-close" type="button" aria-label="Chiudi chat">×</button></div>
 <ol id="js8-chat-history" aria-label="Conversazione"></ol>
 <form id="js8-chat-form">
  <label for="js8-chat-text">Risposta</label>
  <textarea id="js8-chat-text" maxlength="120" rows="3" required></textarea>
  <button id="js8-chat-send" type="submit">Simula risposta</button>
  <button id="js8-tx-prepare" type="button">TX JS8</button>
  <button id="js8-tx-cancel" type="button" hidden>Annulla TX</button>
  <div id="js8-tx-review" hidden>
   <p id="js8-tx-preview"></p>
   <button id="js8-tx-sim" type="button">Conferma simulazione</button>
   <button id="js8-tx-rf" type="button" hidden>Conferma RF su carico</button>
   <button id="js8-tx-back" type="button">Indietro</button>
  </div>
  <p id="js8-tx-status" role="status"></p>
  <span id="js8-chat-status" role="status"></span>
 </form>
</dialog>
<section id="sstv-panel" hidden><h2>SSTV RX</h2><a href="/sstv-gallery">Rullino SSTV</a>
<label for="sstv-rx-mode">Sincronismo</label>
<select id="sstv-rx-mode"><option value="Auto">Auto · VIS o Sync</option><option>Martin M1</option><option>Martin M2</option><option>Robot 36</option><option>Scottie S2</option></select>
<button id="sstv-wait" type="button" aria-pressed="true">Wait Sync</button>
<button id="sstv-lock" type="button" aria-pressed="false">Parti subito</button>
<p id="sstv-status" role="status"></p><div id="sstv-eqsl-calls"></div><img id="sstv-image" alt="Immagine SSTV ricevuta" hidden></section>
</div></div></div><div class="receiver-right"><aside class="decoder-pane" aria-label="Decoder e stato radio">
<h2 id="decoder-title">Stato radio</h2>
<dl id="radio-summary"><dt>Modo</dt><dd id="summary-mode">—</dd><dt>Filtro</dt><dd id="summary-filter">—</dd>
<dt>Potenza impostata</dt><dd id="summary-power">—</dd><dt>CI-V</dt><dd id="summary-civ">—</dd><dt>Orologio controller</dt><dd id="summary-clock">—</dd></dl>
<div id="cw-display" hidden>
<div class="ft8-heading"><strong>Messaggio</strong><button id="cw-skimmer-toggle" type="button" hidden aria-pressed="false">CW Skimmer</button>
<button id="cw-ai" type="button" hidden aria-pressed="false" title="DeepCW Narrow · RX">AI CW OFF</button>
<button id="cw-clear" type="button" hidden title="Cancella testo e schede QRZ di tutti i canali CW" aria-label="CLR · Cancella testo e schede QRZ di tutti i canali CW">CLR</button><div class="cw-readouts">
<span id="cw-speed">— WPM</span><span id="decoder-tones">600 Hz</span></div></div>
<div id="cw-ai-status" role="status" hidden></div>
<div id="cw-qrz-status" hidden><span></span> · <a referrerpolicy="no-referrer">Configura QRZ</a></div>
<div id="cw-eqsl-calls" class="cw-contacts"></div><div id="cw-transcript" class="cw-transcript" role="log" tabindex="0" data-waiting></div>
<div id="cw-skimmer" hidden><div id="cw-skimmer-rows"></div><p id="cw-skimmer-status"></p></div>
</div>
<div class="slot-progress" id="ft8-progress-panel" hidden>
<progress id="ft8-progress" value="0" max="15" aria-label="Audio FT8 acquisito nello slot"></progress>
<div class="slot-progress-text"><span id="ft8-slot">Attesa slot UTC</span>
<span id="ft8-timer">0,0 / 15,0 s</span><span id="ft8-system-clock">Sistema — UTC</span><span id="ft8-clock-offset"></span><span id="ft8-decoding"></span></div></div>
<p id="ft8-preview" hidden></p>
<div id="ft8-results" hidden><label id="wspr-profile-control" hidden>Profilo WSPR <select id="wspr-profile"><option>Fast</option><option>Standard</option></select></label><div class="ft8-heading"><p id="rx" role="status">Attesa del primo slot</p>
<div><button id="cq-only" type="button" aria-pressed="false">Solo CQ</button>
<button id="globe-open" type="button" hidden>Globo FT8</button>
<button id="rx-mini-log" type="button" hidden>Mini-log</button></div></div><div class="scroll"><table>
<thead><tr><th>UTC</th><th>dB</th><th>DT</th><th id="decoded-frequency">Hz</th><th id="decoded-message">Messaggio</th><th>Paese</th><th>km</th></tr></thead><tbody id="rows"></tbody></table></div></div></aside><div id="rbn-cw-slot" class="spot-slot"></div></div></section>
<dialog id="spot-full-dialog" aria-labelledby="spot-full-title"><div class="spot-full-title"><h2 id="spot-full-title"></h2><button type="button" id="spot-full-close" aria-label="Chiudi tutto schermo">X</button></div><div id="spot-full-content"></div></dialog>
<dialog id="ft8-globe" aria-labelledby="globe-title"><div class="globe-title"><h2 id="globe-title">Globo FT8</h2>
<button type="button" id="globe-close" aria-label="Close">×</button></div>
<div id="globe-summary" role="status"></div>
<svg viewBox="0 0 360 360" role="img" aria-label="Mappamondo FT8"></svg>
<div class="globe-controls">
<button type="button" data-globe="0,-30" aria-label="Ruota verso ovest">←</button>
<button type="button" data-globe="30,0" aria-label="Ruota verso nord">↑</button>
<button type="button" data-globe="-30,0" aria-label="Ruota verso sud">↓</button>
<button type="button" data-globe="0,30" aria-label="Ruota verso est">→</button>
<button type="button" id="globe-center">Centra</button>
<button type="button" id="globe-cq-only" aria-pressed="false">Only CQ</button></div>
<label><input id="globe-links" type="checkbox"> Collegamenti</label>
<label for="globe-spot">Stazione visibile</label> <select id="globe-spot"></select>
<p id="globe-detail" role="status"></p></dialog>
<dialog id="antenna-menu"><h2>Accordatore antenna</h2>
<p id="antenna-result" role="status"></p><p id="antenna-measure-live" aria-live="polite"></p>
<div class="band-grid"><button id="antenna-baseline">Misura Prima</button><button id="antenna-compare" hidden>Confronta con radio</button><button id="antenna-tuner" style="background:#184e7b" hidden>Disinserisci</button>
<button id="antenna-tune" style="background:#744a15">Avvia accordatura</button></div>
<form method="dialog"><button>Chiudi</button></form></dialog>
<dialog id="bands"><h2 id="band-title">Selezione banda</h2><div class="band-grid" id="band-buttons"></div>
<button id="band-back" type="button">Chiudi</button></dialog>
<dialog id="frequency-entry"><h2>F-INP</h2>
<form id="frequency-keypad"><label for="frequency-mhz">Frequenza in MHz</label>
<input id="frequency-mhz" inputmode="decimal" autocomplete="off" placeholder="14.074" required>
<div class="band-grid" id="frequency-keys"></div>
<button type="button" id="frequency-clear">Azzera</button>
<button type="button" id="frequency-cancel">Annulla</button><button>ENT</button>
<small id="frequency-error" role="status"></small></form></dialog>
<dialog id="modes" aria-labelledby="mode-title"><h2 id="mode-title">Modo</h2>
<fieldset class="mode-group"><legend>Voce</legend><div class="band-grid">
<button type="button" data-mode="SSB">SSB auto</button>
<button type="button" data-mode="USB">USB</button><button type="button" data-mode="LSB">LSB</button>
<button type="button" data-mode="AM">AM</button><button type="button" data-mode="FM">FM</button>
</div></fieldset>
<fieldset class="mode-group"><legend>CW e RTTY</legend><div class="band-grid">
<button type="button" data-mode="CW">CW</button><button type="button" data-mode="CWR">CW-R</button><button type="button" data-mode="RTTY">RTTY</button><button type="button" data-mode="RTTYR">RTTY-R</button>
</div></fieldset>
<fieldset class="mode-group"><legend>Decoder digitali</legend><div class="band-grid">
<button type="button" data-mode="FT8">FT8</button><button type="button" data-mode="FT4">FT4</button><button type="button" data-mode="WSPR">WSPR</button><button type="button" data-mode="SSTV">SSTV</button><button type="button" data-mode="MSK144">MSK144</button><button type="button" data-mode="JS8">JS8Call</button><button type="button" data-mode="APRS">APRS</button><button type="button" data-mode="RPR">RPR</button>
</div></fieldset>
<fieldset class="mode-group marine-modes"><legend>MARINE RX</legend><div class="band-grid">
<button type="button" data-marine="NAVTEX">NAVTEX</button>
<button type="button" data-marine="DSC">DSC</button>
<button type="button" data-marine="WXFAX">WXFAX</button>
</div></fieldset>
<form method="dialog"><button>Chiudi</button></form></dialog></main>
<dialog id="filters"><h2>Filtro IF</h2><div class="band-grid">
<button type="button" data-filter="1">FIL1</button><button type="button" data-filter="2">FIL2</button><button type="button" data-filter="3">FIL3</button>
</div><form method="dialog"><button>Chiudi</button></form></dialog>
<dialog id="civ-settings"><h2>Impostazioni CI-V</h2>
<form id="civ-form"><label for="civ-baud">Velocità</label><select id="civ-baud">
<option value="4800">4800 baud</option><option value="9600">9600 baud</option>
<option value="19200">19200 baud</option><option value="38400">38400 baud</option>
<option value="57600">57600 baud</option><option value="115200">115200 baud</option>
</select><button>Prova e salva</button><button type="button" id="civ-close">Chiudi</button></form>
<p>Usa la velocità impostata sulla radio, oppure lascia la radio su Auto.</p>
<small id="civ-result" role="status"></small></dialog>
<dialog id="data-mod-dialog"><h2>DATA MOD</h2>
<p id="data-mod-current"></p>
<form id="data-mod-form"><label for="data-mod-select">Ingresso in modo DATA</label>
<select id="data-mod-select" required>
<option value="" disabled>Seleziona sorgente</option><option value="2">MIC/ACC</option><option value="3">USB</option>
</select><button>Applica</button><button type="button" id="data-mod-close">Chiudi</button></form>
<p id="data-mod-result" role="status"></p></dialog>
<dialog id="clock-settings"><h2>Orologio</h2><p id="ntp-status"></p>
<button type="button" id="clock-sync">Aggiorna data e ora della radio</button>
<button type="button" id="clock-close">Chiudi</button><p id="clock-result" role="status"></p></dialog>
<dialog id="ft8-config"><h2>Locator FT8</h2><form id="locator-form">
<label for="locator-value">Maidenhead</label><input id="locator-value" maxlength="6" placeholder="JN45AC" autocomplete="off" autocapitalize="characters" spellcheck="false">
<button>Salva</button><button type="button" id="locator-close">Chiudi</button></form>
<p>La distanza è calcolata fra i centri dei locator.</p><small id="locator-result" role="status"></small></dialog>
<dialog id="ft8-log-dialog"><h2>Registra QSO FT8</h2>
<form id="ft8-log-form">
<div class="adif-fields">
<label>Corrispondente <input name="call" required maxlength="11" autocapitalize="characters" spellcheck="false"></label>
<label>Inizio UTC <input name="start" type="datetime-local" step="1" required></label>
<label>Frequenza RF (MHz) <input name="mhz" type="number" min="0.03" max="24250" step="0.000001" required></label>
<label>Locator corrispondente <input name="grid" maxlength="8" autocapitalize="characters" spellcheck="false"></label>
<label>Rapporto inviato (dB) <input name="sent" maxlength="3"></label>
<label>Rapporto ricevuto (dB) <input name="received" maxlength="3"></label></div>
<p id="ft8-log-status" role="status"></p>
<button type="submit">Salva QSO</button><button type="button" id="ft8-log-close">Chiudi</button>
</form></dialog>
<script>
const uiLocale='it', uiLabels={};
const t=label=>uiLabels[label]||label;
const el=id=>document.getElementById(id);
function eqslBadge(){const b=document.createElement('span');b.className='eqsl-badge eqsl-inline';b.textContent='eQSL';b.title='eQSL Authenticity Guaranteed';return b;}
function showEqslCalls(id,calls){const node=el(id),key=(calls||[]).join(' ');if(node.dataset.calls===key)return;node.dataset.calls=key;node.replaceChildren(...(calls||[]).map(call=>{const span=document.createElement('span');span.textContent=call+' ';span.append(eqslBadge());return span;}));}
function cwQrzStatus(s,visible){
 const box=el('cw-qrz-status');
 box.hidden=!visible;
 if(!visible)return;
 const it=uiLocale==='it';
 const labels=it?{off:'non configurato',ready:'attivo',limited:'dati limitati',login:'verifica accesso',config:'verifica configurazione',offline:'non disponibile'}
  :{off:'not configured',ready:'active',limited:'limited data',login:'check login',config:'check settings',offline:'unavailable'};
 const status=s.cwQrzXml||'off';
 if(box.dataset.status===status)return;
 box.dataset.status=status;
 box.querySelector('span').textContent='QRZ XML · '+(labels[status]||status);
 box.querySelector('a').textContent=it?'Configura QRZ':'QRZ settings';
}
function zoomCwPhoto(img,call,source){
 const viewer=document.createElement('dialog');
 viewer.id='cw-photo-zoom';
 const heading=document.createElement('header');
 const caption=document.createElement('span');
 caption.id='cw-photo-title';caption.textContent=call+' · '+source;
 viewer.setAttribute('aria-labelledby',caption.id);
 const close=document.createElement('button');close.type='button';close.textContent='×';
 close.setAttribute('aria-label',uiLocale==='it'?'Chiudi':'Close');
 close.onclick=()=>viewer.close();
 const full=img.cloneNode(false);full.removeAttribute('class');
 heading.append(caption,close);viewer.append(heading,full);
 viewer.addEventListener('close',()=>viewer.remove(),{once:true});
 document.body.append(viewer);viewer.showModal();
}
function showCwQrzCalls(node,contacts){
 const key='qrz:'+JSON.stringify(contacts??null);
 if(node.dataset.calls===key)return;
 node.dataset.calls=key;
 node.replaceChildren(...(contacts?.stations??[]).map(station=>{
  const {call,code,flag,country,eqsl,qrz}=station;
  const row=document.createElement('div');row.className='cw-contact';
  const label=document.createElement('span');label.className='kind';label.textContent=contacts.kind;
  const link=document.createElement('a');link.className='qrz-call';
  link.href='https://www.qrz.com/db/'+encodeURIComponent(qrz);link.target='_blank';link.rel='noopener noreferrer';
  link.textContent=call;link.title='QRZ · '+qrz;
  const place=document.createElement('span');place.className='place';
  if(flag){
   const icon=document.createElement('img');icon.src='data:image/png;base64,'+flag;icon.alt='';place.append(icon);
  }
  const name=country==='Sicily'?t('Sicilia'):
   (/^[a-z]{2}$/i.test(code||'')?countryNames.of(code.toUpperCase()):null);
  place.append(document.createTextNode(name||country||'—'));
  const summary=document.createElement('div');summary.className='station-summary';
  summary.append(label,link,place);
  if(eqsl)summary.append(eqslBadge());
  row.append(summary);
  const profile=station.profile;
  if(profile){
   const details=document.createElement('div');details.className='profile';
   if(/^\/cw-qrz-photo\/[0-9a-f]{24}$/.test(profile.photo||'')){
    const img=document.createElement('img');img.className='portrait';
    const local=profile.photoSource==='local';
    const bio=profile.photoSource==='bio';
    const source=bio?'Bio QRZ':local?(uiLocale==='it'?'Foto locale':'Local photo'):'QRZ';
    img.alt=source+' '+call;
    const item=document.createElement('button');item.type='button';item.className='photo-button';
    item.title=(uiLocale==='it'?'Ingrandisci foto':'Enlarge photo')+' · '+call+' · '+source;
    item.setAttribute('aria-label',item.title);
    item.onclick=()=>zoomCwPhoto(img,call,source);
    item.append(img);
    if(local||bio){item.classList.add(local?'local-photo':'bio-photo');item.append(source);}
    img.onerror=()=>{item.remove();if(!details.childElementCount)details.remove();};
    img.src=profile.photo;details.append(item);
   }
   const fields=document.createElement('dl');
   for(const [key,value] of [['Name',profile.name],['QTH',profile.qth]]){
    if(!value)continue;
    const title=document.createElement('dt'),data=document.createElement('dd');
    title.textContent=key+':';data.textContent=value;
    fields.append(title,data);
   }
   if(fields.childElementCount)details.append(fields);
   else if(profile.status==='missing'){
    const missing=document.createElement('span');
    missing.textContent=uiLocale==='it'?'Profilo QRZ non trovato':'No QRZ record';
    details.append(missing);
   }
   if(details.childElementCount)row.append(details);
  }
  const open=link.cloneNode(false);open.className='qrz-link';open.textContent='QRZ';
  open.setAttribute('aria-label','QRZ '+call);row.append(open);
  return row;
 }));
}

document.querySelector('.decoder-pane').append(el('ft8-identity'));
el('audio-scale').after(el('ft8-tx-panel'),el('msk-tx-panel'));
const languageMenu=el('panel-language');
languageMenu.value=uiLocale;
el("language-flag").dataset.lang=uiLocale;
languageMenu.onchange=async()=>{
 el("language-flag").dataset.lang=languageMenu.value;
 try{
  const result=await fetch('/language',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({language:languageMenu.value})});
  if(result.ok){location.reload();return;}
 }catch(error){}
 languageMenu.value=uiLocale;
 el("language-flag").dataset.lang=uiLocale;
};
const uiText=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT,{
 acceptNode:n=>n.parentElement.closest('script,style')?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT
});
while(uiText.nextNode()){
 const node=uiText.currentNode, source=node.nodeValue.trim();
 if(Object.hasOwn(uiLabels,source))node.nodeValue=node.nodeValue.replace(source,t(source));
}
for(const node of document.querySelectorAll('dialog [aria-label],main [aria-label]')){
 const label=node.getAttribute('aria-label');
 if(Object.hasOwn(uiLabels,label))node.setAttribute('aria-label',t(label));
}
const wifiUrl=new URL(location.href);wifiUrl.protocol='https:';wifiUrl.port='8443';wifiUrl.pathname='/';wifiUrl.search='';wifiUrl.hash='';el('wifi-panel-link').href=wifiUrl.href;
const qrzPanelUrl=new URL('/qrz',wifiUrl);
el('qrz-panel-link').href=qrzPanelUrl.href;
el('cw-qrz-status').querySelector('a').href=qrzPanelUrl.href;
const rfPower=el('rf-power'), rfPowerValue=el('rf-power-value');
rfPower.oninput=()=>{rfPowerValue.textContent=rfPower.value+'%';};
rfPower.onchange=async()=>{
 await radioCommand('/rf-power',{percent:Number(rfPower.value)});
 if(currentState?.rfPower!=null){
  rfPower.value=currentState.rfPower;
  rfPowerValue.textContent=currentState.rfPower+'%';
 }
};
const audioWidth=3000;
let shown, currentState, radioBusy=false;
const pendingSteps=[];
let ft8RxHistory=[], ft8RxHistoryKey=null;
const dxDialog=el('dx-cluster'), dxBand=el('dx-band'), dxMode=el('dx-mode');
const rbnPanel=el('dx-rbn'), rbnBand=el('rbn-band'), rbnSpeed=el('rbn-speed'), rbnStatus=el('rbn-status');
const rbnRegion=el('rbn-region'), rbnSort=el('rbn-sort'), rbnDirection=el('rbn-direction');
let rbnTimer, rbnRevision=0, rbnKey='', rbnDescending=true, rbnSelection=null;
let rbnInCw=null;
const rbnOpen=el('rbn-open'), rbnLayout=document.querySelector('.live-panel');
const receiverStack=document.querySelector('.receiver-stack'), audioPane=el('audio-pane');
const spotLeft=el('left-spot-slot'),spotRight=el('rbn-cw-slot'),spotDialog=el('spot-full-dialog');
let spotSwapped=false,fullSpotPanel=null;
function movePanel(node,target){if(node.parentElement!==target)target.append(node);}
function updateRbnLayout(cw){
 rbnInCw=cw;
 const panel=rbnPanel.open?rbnPanel:dxDialog.open?dxDialog:null;
 const swapped=!!panel&&spotSwapped;
 for(const [item,home] of [[rbnPanel,el('rbn-home')],[dxDialog,el('dx-home')]]){
  if(item===fullSpotPanel)continue;
  movePanel(item,item===panel?(swapped?spotLeft:spotRight):home);
 }
 movePanel(audioPane,swapped?spotRight:receiverStack);
 el('rbn-home-link').hidden=true;
 rbnLayout.toggleAttribute('data-spot-open',!!panel);
 rbnLayout.toggleAttribute('data-spot-swapped',swapped);
 rbnLayout.toggleAttribute('data-rbn-open',cw&&window.innerWidth>900&&rbnPanel.open);
 rbnOpen.setAttribute('aria-pressed',String(rbnPanel.open));
 el('dx-open').setAttribute('aria-pressed',String(dxDialog.open));
 for(const button of document.querySelectorAll('[data-spot-swap]'))button.setAttribute('aria-pressed',String(swapped));
}
for(const button of document.querySelectorAll('[data-spot-swap]'))button.onclick=()=>{
 spotSwapped=!spotSwapped;updateRbnLayout(rbnInCw===true);
};
for(const button of document.querySelectorAll('[data-spot-full]'))button.onclick=()=>{
 const panel=button.closest('details');
 fullSpotPanel=panel;el('spot-full-title').textContent=panel.querySelector('summary').textContent;
 movePanel(panel,el('spot-full-content'));spotDialog.showModal();el('spot-full-close').focus();
};
el('spot-full-close').onclick=()=>spotDialog.close();
spotDialog.addEventListener('close',()=>{
 const panel=fullSpotPanel;fullSpotPanel=null;updateRbnLayout(rbnInCw===true);
 if(panel?.open)panel.querySelector('[data-spot-full]').focus({preventScroll:true});
});
el('rbn-home-link').onclick=()=>rbnPanel.scrollIntoView({block:'nearest'});
window.addEventListener('resize',()=>updateRbnLayout(rbnInCw===true));
rbnOpen.onclick=()=>{
 rbnPanel.open=!rbnPanel.open;
 if(rbnPanel.open&&window.innerWidth<=900)rbnPanel.scrollIntoView({block:'nearest'});
};
function rbnSpotKey(spot){return JSON.stringify([spot.call,spot.hz,spot.utc]);}
function rbnStationKey(spot){return JSON.stringify([spot.call,spot.hz]);}
function updateRbnSelection(){
 const buttons=[...el('rbn-spots').querySelectorAll('.rn-tune')];
 const selected=rbnSelection&&(buttons.find(button=>button.dataset.spot===rbnSelection.key)
   ||buttons.find(button=>button.dataset.station===rbnSelection.station));
 for(const button of buttons)button.setAttribute('aria-pressed',String(button===selected));
}
for(const band of __RBN_BANDS__)rbnBand.add(new Option(band+' m',band));
for(const speed of __RBN_SPEEDS__)rbnSpeed.add(new Option(speed,speed));

function showRbnStatus(message){
 rbnStatus.textContent=message;
 rbnStatus.hidden=!message;
}

function rbnTuneState(status,text){const badge=el("rbn-tune-state");badge.hidden=false;badge.dataset.state=status;badge.textContent=text;}
async function tuneRbn(spot){
 if(radioBusy)return;
 radioBusy=true;
 rbnTuneState("wait","Sintonia in corso · "+spot.call+" · "+(spot.hz/1e6).toFixed(6)+" MHz");
 try{
  const response=await fetch('/dx-tune',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({source:spot.source||'rbn',hz:spot.hz,call:spot.call})});
  const result=await response.json();
  if(response.ok&&(result.spotHz??result.hz)===spot.hz&&['CW','CWR'].includes(result.mode)){
   rbnSelection={key:rbnSpotKey(spot),station:rbnStationKey(spot)};
   updateRbnSelection();
   rbnTuneState("ok","VFO confermato · "+spot.call+" · "+(result.hz/1e6).toFixed(6)+" MHz");
   await refresh();
  }else rbnTuneState("error","Sintonia fallita · "+(result.message||"CI-V non confermato"));
 }catch{rbnTuneState("error","Sintonia fallita · RBN non disponibile");}
 finally{radioBusy=false;sendSteps();}
}

const rnMine=el('rbn-mine'),rnCountry=el('rbn-country'),rnMin=el('rbn-min');
let rnOwn=false,rnFocus='',rnPage=0,rnGlobe=false,rnSaved=null;
const rnFilters=[rbnBand,rbnSpeed,rbnRegion,rnCountry,rnMin,rbnSort];
const rnBadges=[el('rbn-only-mc'),el('rbn-only-eqsl')];
for(const value of [0,5,10,15,20,25,30,40])rnMin.add(new Option('≥ '+value+' dB',value));
function rnToggle(on){
 rnGlobe=on;
 el('rn-world').hidden=!on;el('rn-body').classList.toggle('mapped',on);
 el('rbn-map').setAttribute('aria-pressed',String(on));
 el('rbn-list').setAttribute('aria-pressed',String(!on));
 if(!on)rnResetView();
 void refreshRbn();
}
function rnReset(){
 rnPage=0;rnResetView();
 el('rbn-back').hidden=!rnFocus;
 changeRbnFilters();
}
el('rbn-map').onclick=()=>rnToggle(true);
el('rbn-list').onclick=()=>rnToggle(false);
el('rbn-back').onclick=()=>{rnFocus='';rnReset();};
rnMine.onclick=()=>{
 rnOwn=!rnOwn;rnFocus='';
 rnMine.setAttribute('aria-pressed',String(rnOwn));
 if(rnOwn){
  rnSaved=[rnFilters.map(f=>f.value),rnBadges.map(b=>b.getAttribute('aria-pressed')),rbnDescending];
  rnFilters.forEach(f=>f.selectedIndex=0);rbnSort.value='utc';rbnDescending=true;
  rnBadges.forEach(b=>b.setAttribute('aria-pressed','false'));
 }else{
  rnFilters.forEach((f,i)=>{
   const v=rnSaved[0][i];
   if(f===rnCountry&&v&&![...f.options].some(o=>o.value===v))f.add(new Option(v,v));
   f.value=v;
  });
  rnBadges.forEach((b,i)=>b.setAttribute('aria-pressed',rnSaved[1][i]));
  rbnDescending=rnSaved[2];
 }
 rbnDirection.textContent=rbnDescending?'↓':'↑';
 rnReset();
};
// RBN rotation stays in the client. A normal spot refresh replaces paths, not the view.
const rnDisc=el('rn-disc'),rnCtx=rnDisc.getContext('2d');
const rnRad=Math.PI/180;
let rnScene=null,rnView=null,rnDrag=null,rnFrame=0;
function rnVector([lat,lon]){
 const a=lat*rnRad,b=lon*rnRad;
 return [Math.cos(a)*Math.cos(b), Math.cos(a)*Math.sin(b), Math.sin(a)];
}
function rnArc(a,b){
 const start=rnVector(a),end=rnVector(b);
 const angle=Math.acos(Math.max(-1,Math.min(1,start.reduce((sum,n,i)=>sum+n*end[i],0))));
 if(angle<1e-6||Math.PI-angle<1e-6)return [];
 const count=Math.max(4,Math.ceil(angle/.05));
 return Array.from({length:count+1},(_,i)=>{
  const t=i/count,p=Math.sin((1-t)*angle),q=Math.sin(t*angle);
  return start.map((n,k)=>(n*p+end[k]*q)/Math.sin(angle));
 });
}
function rnOutline(ring){
 const points=[];
 for(let i=1;i<ring.length;i++){
  const [lon,lat]=ring[i-1];
  const dx=(ring[i][0]-lon+540)%360-180,dy=ring[i][1]-lat,n=Math.max(1,Math.ceil(Math.max(Math.abs(dx),Math.abs(dy))/3));
  for(let j=0;j<n;j++)points.push(rnVector([lat+j*dy/n,lon+j*dx/n]));
 }
 points.push(rnVector([...ring[ring.length-1]].reverse()));
 return {points,closed:ring[0].every((v,k)=>v===ring[ring.length-1][k])};
}
function rnSetScene(scene){
 const grid=[];
 for(let lat=-60;lat<=60;lat+=30)grid.push(Array.from({length:121},(_,i)=>rnVector([lat,3*i])));
 for(let lon=0;lon<360;lon+=30)grid.push(Array.from({length:61},(_,i)=>rnVector([3*i-90,lon])));
 const pins=new Map(),pin=pos=>{
  const id=pos.join(',');
  if(!pins.has(id))pins.set(id,{v:rnVector(pos)});
  return pins.get(id);
 };
 const arcs=scene.paths.map(([a,b,k])=>{
  pin(a).tx=true;pin(b).rx??=scene.colors[k];
  return {points:rnArc(a,b),color:scene.colors[k]};
 });
 rnScene={grid,coast:scene.coast.map(rnOutline),arcs,pins,labels:scene.labels,home:scene.center};
 rnView??=scene.center;
 rnPaint();
}
function rnPaint(){
 if(rnFrame)return;
 rnFrame=requestAnimationFrame(()=>{
  rnFrame=0;
  const c=rnCtx;
  c.clearRect(0,0,880,880);
  if(!rnScene||!rnView)return;
  const rnRadius=425*rnZoom;
  const [a,b]=rnView.map(deg=>deg*rnRad);
  const sa=Math.sin(a),ca=Math.cos(a),sb=Math.sin(b),cb=Math.cos(b);
  const project=([x,y,z])=>{
   const dx=x*cb+y*sb;
   return [(y*cb-x*sb)*rnRadius,(sa*dx-ca*z)*rnRadius,sa*z+ca*dx];
  };
  // Clip each segment at the horizon. Land crossing it follows the rim.
  function path(points,fill,stroke,width){
   const ps=points.map(project);
   let i=ps.findIndex(p=>p[2]>=0);
   if(i<0)return;
   if(fill&&i)ps.push(...ps.splice(0,i));
   c.beginPath();
   let prev=ps[0],exit=null;
   if(prev[2]>=0)c.moveTo(prev[0],prev[1]);
   for(let j=1;j<=ps.length;j++){
    const p=ps[j]||(fill?ps[0]:null);
    if(!p)break;
    if((p[2]<0)!==(prev[2]<0)){
     const t=prev[2]/(prev[2]-p[2]);
     const angle=Math.atan2(prev[1]+(p[1]-prev[1])*t,prev[0]+(p[0]-prev[0])*t);
     const x=rnRadius*Math.cos(angle),y=rnRadius*Math.sin(angle);
     if(p[2]<0){c.lineTo(x,y);exit=angle;}
     else if(fill&&exit!==null)c.arc(0,0,rnRadius,exit,angle,Math.sin(angle-exit)<0);
     else c.moveTo(x,y);
    }
    if(p[2]>=0)c.lineTo(p[0],p[1]);
    prev=p;
   }
   if(fill){c.closePath();c.fillStyle=fill;c.fill();}
   if(stroke){c.lineWidth=width;c.strokeStyle=stroke;c.stroke();}
  }
  function dot(x,y,r,fill,border,width){
   c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fillStyle=fill;c.fill();
   c.strokeStyle=border;c.lineWidth=width;c.stroke();
  }
  c.save();c.translate(440,440);
  dot(0,0,rnRadius,'#0c2e45','#3a98c2',4);
  for(const r of rnScene.coast)if(r.closed)path(r.points,'#20566a');
  for(const line of rnScene.grid)path(line,null,'#32728b',1.25);
  for(const r of rnScene.coast)path(r.points,null,'#5e9bb0',2);
  for(const arc of rnScene.arcs)path(arc.points,null,arc.color,3);
  const visible=new Map(),used=[];
  for(const [id,pin] of rnScene.pins){
   const [x,y,z]=project(pin.v);
   if(z>=0&&Math.max(Math.abs(x),Math.abs(y))<=439){visible.set(id,{x,y,...pin});used.push([x-16,y-16,x+16,y+16]);}
  }
  c.font='bold 31px system-ui';c.textAlign='center';c.textBaseline='middle';
  for(const [pos,tx,call] of rnScene.labels){
   const pt=visible.get(pos.join(','));
   if(!pt)continue;
   const {x,y}=pt,half=c.measureText(call).width/2+17,side=x<0?-1:1;
   const options=tx?[[0,111]]:[];
   for(const sign of [side,-side])for(const dy of [-97,97,0,-180,180])options.push([sign*(half+70),dy]);
   for(const [dx,dy] of options){
    const l=x+dx-half,r=l+half*2,t=y+dy-28,b=t+56;
    if(l<-428||r>428||t<-428||b>428||used.some(([i,u,j,v])=>l<=j+8&&r>=i-8&&t<=v+8&&b>=u-8))continue;
    c.strokeStyle=tx?'#fff1bd':'#c4eeff';c.lineWidth=3;
    c.beginPath();c.moveTo(x,y);c.lineTo(x+dx,y+dy);c.stroke();
    c.beginPath();if(c.roundRect)c.roundRect(l,t,r-l,b-t,12);else c.rect(l,t,r-l,b-t);
    c.fillStyle='#081b2a';c.fill();c.lineWidth=2;c.stroke();
    c.fillStyle=c.strokeStyle;c.fillText(call,x+dx,y+dy);
    used.push([l,t,r,b]);break;
   }
  }
  for(const {x,y,rx,tx} of visible.values()){
   if(rx)dot(x,y,8,rx,'#071522',3);
   if(tx){c.beginPath();c.moveTo(x,y-10);c.lineTo(x-9,y+7);c.lineTo(x+9,y+7);c.closePath();
    c.fillStyle='#fff1bd';c.fill();c.strokeStyle='#182835';c.lineWidth=2;c.stroke();}
  }
  c.restore();
  rnDisc.dataset.view=rnView.map(v=>v.toFixed(2)).join(',');
 });
}
function rnRotate(camera,dlat,dlon){
 rnView=[Math.min(90,Math.max(-90,camera[0]+dlat)),((camera[1]+dlon+180)%360+360)%360-180];
 rnPaint();
}
const rnLevels=[1,1.5,2,3,4,6,8];
let rnZoom=1;
function rnScale(value){
 rnZoom=value;
 el('rn-zoom').textContent=rnZoom.toLocaleString(uiLocale)+'×';
 el('rn-out').disabled=value===rnLevels[0];
 el('rn-in').disabled=value===rnLevels[rnLevels.length-1];
 rnPaint();
}
// Retain the geographic point under the wheel for an orthographic view.
// Fall back to the center if the point would go over the horizon or a pole.
function rnAnchor(x,y,scale){
 const x0=x/rnZoom,y0=y/rnZoom,x1=x/scale,y1=y/scale;
 if(Math.hypot(x0,y0)>=1||Math.hypot(x1,y1)>=1)return;
 const z0=Math.sqrt(1-x0*x0-y0*y0),z1=Math.sqrt(1-x1*x1-y1*y1);
 const a=rnView[0]*rnRad,forward=z0*Math.cos(a)-y0*Math.sin(a);
 const ratio=(z0*Math.sin(a)+y0*Math.cos(a))/Math.hypot(z1,y1);
 if(Math.abs(ratio)>1)return;
 let angle=Math.asin(ratio);
 if(forward<0)angle=Math.sign(angle)*Math.PI-angle;
 const lat=angle-Math.atan2(y1,z1);
 if(Math.abs(lat)>Math.PI/2)return;
 const turn=Math.atan2(x0,forward)-Math.atan2(x1,z1*Math.cos(lat)-y1*Math.sin(lat));
 rnRotate(rnView,lat/rnRad-rnView[0],turn/rnRad);
}
function rnZoomBy(step,point){
 if(!rnView||rnDrag)return;
 const next=rnLevels[rnLevels.indexOf(rnZoom)+step];
 if(!next)return;
 if(point)rnAnchor(point[0],point[1],next);
 rnScale(next);
}
function rnHome(){
 rnView=rnScene.home;
 rnScale(1);
}
el('rn-in').onclick=()=>rnZoomBy(1);
el('rn-out').onclick=()=>rnZoomBy(-1);
for(const [id,key] of [['rn-in','Ingrandisci il globo'],['rn-out','Riduci il globo']])
 el(id).setAttribute('aria-label',t(key));
let rnWheelSum=0,rnWheelTime=0;
rnDisc.addEventListener('wheel',e=>{
 if(!rnView||!e.deltaY||e.ctrlKey||e.metaKey)return;
 const box=rnDisc.getBoundingClientRect(),radius=box.width*425/880;
 const x=(e.clientX-box.left-box.width/2)/radius,y=(box.top+box.height/2-e.clientY)/radius;
 if(Math.hypot(x,y)>rnZoom)return;
 e.preventDefault();e.stopPropagation();
 if(rnDrag)return;
 // Group fine trackpad deltas into steps. A mouse notch moves one level.
 if(e.timeStamp-rnWheelTime>180||rnWheelSum*e.deltaY<0)rnWheelSum=0;
 rnWheelTime=e.timeStamp;
 rnWheelSum+=e.deltaY;
 if(e.deltaMode===0&&Math.abs(rnWheelSum)<30)return;
 rnWheelSum=0;
 rnZoomBy(e.deltaY<0?1:-1,[x,y]);
},{passive:false});
function rnResetView(){
 rnScene=rnView=rnDrag=null;
 rnDisc.classList.remove('dragging');
 delete rnDisc.dataset.view;
 rnScale(1);
}
rnDisc.onpointerdown=e=>{
 if(!rnView||rnDrag||e.button!==0||!e.isPrimary)return;
 const box=rnDisc.getBoundingClientRect();
 const x=e.clientX-box.left-box.width/2,y=e.clientY-box.top-box.height/2;
 if(Math.hypot(x,y)>box.width*rnZoom/2)return;
 e.preventDefault();
 rnDrag={id:e.pointerId,x:e.clientX,y:e.clientY,view:rnView,scale:180/(box.width*rnZoom),moved:false};
 rnDisc.setPointerCapture(e.pointerId);
 rnDisc.classList.add('dragging');
};
rnDisc.onpointermove=e=>{
 if(rnDrag?.id!==e.pointerId)return;
 const dx=e.clientX-rnDrag.x,dy=e.clientY-rnDrag.y;
 if(!rnDrag.moved&&Math.hypot(dx,dy)<5)return;
 rnDrag.moved=true;
 rnRotate(rnDrag.view,dy*rnDrag.scale,-dx*rnDrag.scale);
};
function rnEndDrag(e){
 if(rnDrag?.id!==e.pointerId)return;
 if(e.type==='pointerup')rnDisc.onpointermove(e);
 rnDrag=null;
 rnDisc.classList.remove('dragging');
}
rnDisc.onpointerup=rnDisc.onpointercancel=rnDisc.onlostpointercapture=rnEndDrag;
rnDisc.onkeydown=e=>{
 if(!rnView)return;
 const delta={ArrowLeft:[0,-15],ArrowRight:[0,15],ArrowUp:[15,0],ArrowDown:[-15,0]}[e.key];
 if(e.ctrlKey||e.metaKey)return;
 if(e.key==='Home')rnHome();
 else if(e.key==='+'||e.key==='=')rnZoomBy(1);
 else if(e.key==='-')rnZoomBy(-1);
 else if(delta)rnRotate(rnView,delta[0]/rnZoom,delta[1]/rnZoom);
 else return;
 e.preventDefault();rnPaint();
};
for(const [id,delta] of [['rn-west',-45],['rn-center',0],['rn-east',45]])
 el(id).onclick=()=>{
  if(!rnView)return;
  if(delta)rnRotate(rnView,0,delta/rnZoom);
  else rnHome();
 };
for(const [id,delta] of [['rn-prev',-1],['rn-next',1]])
 el(id).onclick=()=>{rnPage=Math.max(0,rnPage+delta);el('rbn-spots').scrollTop=0;void refreshRbn();};
function rnNode(tag,cls,text){
 const n=document.createElement(tag);n.className=cls;
 if(text!=null)n.textContent=text;
 return n;
}
function rnCountryName(data,k){
 return (/^[a-z]{2}$/.test(k)&&countryNames.of(k.toUpperCase()))||data.places[k]?.country||'—';
}
function rnStation(data,role,call,code,badges){
 const n=rnNode('div','rn-call'),title=rnNode('b','',call),sub=rnNode('small','');
 const country=rnCountryName(data,code),flag=data.places[code]?.flag;
 n.title=role+' · '+call+' · '+country;title.dataset.role=role;
 if(flag){
  const img=rnNode('img','');img.alt='';img.src='data:image/png;base64,'+flag;sub.append(img);
 }
 sub.append(rnNode('i','',country));
 if(badges)sub.append(rnNode('em','',badges));
 n.append(title,sub);return n;
}
function rnRow(data,spot){
 const row=rnNode('div','rn-row');
 const utc=rnNode('time','',spot.utc);utc.title=spot.day+' · '+spot.utc+' UTC';
 if(rnOwn)utc.append(rnNode('small','',spot.day));
 const tx=rnStation(data,'TX',spot.call,spot.tx,[spot.eqsl?'eQSL':'',spot.mc?'MC':''].filter(Boolean).join(' '));
 const rx=rnStation(data,'RX',spot.spotter,spot.rx);
 const tune=rnNode('button','rn-tune',(spot.hz/1e6).toFixed(6));
 tune.type='button';tune.dataset.spot=rbnSpotKey(spot);tune.dataset.station=rbnStationKey(spot);
 tune.setAttribute('aria-pressed','false');tune.disabled=rnOwn||!spot.recent;
 tune.title=tune.disabled?'MHz':t('Sintonia')+' · '+spot.call+' · MHz';
 tune.append(rnNode('small','',(spot.wpm||'—')+' WPM'));
 if(!tune.disabled)tune.onclick=()=>void tuneRbn(spot);
 const db=spot.snr;
 const meter=rnNode('div','rn-db '+(db==null?'':db>=20?'rn-good':db>=10?'rn-mid':'rn-weak'),db==null?'—':db+' dB');
 meter.style.setProperty('--snr',db==null?'0%':Math.min(100,Math.max(5,db*2.5))+'%');
 if(spot.deltaS!=null){
  const ds=spot.deltaS.toLocaleString(uiLocale,{minimumFractionDigits:1,maximumFractionDigits:1,signDisplay:'exceptZero'});
  meter.title=t('ΔS stimato sul rumore · 6 dB per punto S');
  meter.append(rnNode('small','','≈ '+ds+' S'),rnNode('i',''));
 }
 const more=rnNode('button','rn-more',rnFocus||rnOwn?spot.band+' m':spot.receivers+' / '+spot.countries);
 more.type='button';more.disabled=!!rnFocus||rnOwn;
 if(!rnFocus&&!rnOwn){
  more.title=t('Rapporti')+' · '+spot.call;
  more.append(rnNode('small','',t('Dettagli')+' ›'));
  more.onclick=()=>{rnFocus=spot.call;rnReset();};
 }
 row.append(utc,tx,tune,rx,meter,more);
 return row;
}
function rnRender(data){
 const selected=rnCountry.value;
 const keys=new Set(data.options);
 if(selected)keys.add(selected);
 const countries=Array.from(keys,k=>[rnCountryName(data,k),k]).sort((a,b)=>a[0].localeCompare(b[0]));
 if(rnCountry.dataset.keys!==JSON.stringify(countries)){
  rnCountry.replaceChildren(new Option(t('Tutti'),''),...countries.map(([label,k])=>new Option(label==='—'?k:label,k)));
  rnCountry.value=selected;rnCountry.dataset.keys=JSON.stringify(countries);
 }
 rnPage=data.page;
 const own=data.own||'—';
 el('rbn-scope').textContent=rnOwn?own+' · '+t('Storico locale')+' · 24 h':
     (rnFocus?t('Rapporti')+' · '+rnFocus:t('RBN ufficiale'))+' · 20 min';
 el('rbn-counts').textContent=[data.calls+' TX',data.receivers+' RX',data.countries+' '+t('Paesi'),data.reports+' '+t('rapporti')].join('  ·  ');
 const status=[];
 if(!data.own)status.push(t('Imposta il nominativo di stazione'));
 else if(!data.status.includes('Live'))status.push(t(data.status));
 if(!data.spots.length)status.push(t(rnOwn?'Nessun rapporto locale con questi filtri':'Nessuno spot con questi filtri'));
 if(data.historyError)status.push(t('Storico non disponibile'));
 showRbnStatus(status.join(' · '));
 if(rnGlobe&&data.scene){
  rnSetScene(data.scene);
  el('rn-note').textContent=t('Trascina per ruotare')+' · '+t('Zoom con la rotellina')+' · '+t('Posizioni indicative per entità DXCC')+' · '+data.routes+(data.routes<data.routeCount?'/'+data.routeCount:'')+' '+t('tratte');
 }
 el('rn-last').textContent=rnFocus||rnOwn?t('Banda'):'RX / '+t('Paesi');
 el('rn-help').textContent=rnOwn?t('Rapporti raccolti con RBN attivo')+' · UTC':
  (rnFocus?t('Rapporti')+' · UTC':t('Ultimo rapporto per TX'))+' · '+t('Tocca la frequenza per la sintonia');
 el('rn-help').textContent+='  ·  '+t('ΔS stimato sul rumore · 6 dB per punto S');
 const key=JSON.stringify([rnFocus,rnOwn,data.spots]);
 if(key!==rbnKey){
  rbnKey=key;
  el('rbn-spots').replaceChildren(...data.spots.map(s=>rnRow(data,s)));
  updateRbnSelection();
 }
 el('rn-prev').disabled=!rnPage;el('rn-next').disabled=(rnPage+1)*40>=data.total;
 el('rn-footer').hidden=!rnPage&&data.total<=40;
 el('rn-page').textContent=data.total?(rnPage*40+1)+'–'+(rnPage*40+data.spots.length)+' / '+data.total:'0 / 0';
}
async function refreshRbn(){
 clearTimeout(rbnTimer);
 const revision=++rbnRevision;
 try{
  const args=new URLSearchParams({source:'official',reports:'1',band:rbnBand.value,speed:rbnSpeed.value,
   region:rbnRegion.value,sort:rbnSort.value,rx:rnCountry.value,min:rnMin.value,
   mc:rnBadges[0].getAttribute('aria-pressed')==='true'?'1':'0',
   eqsl:rnBadges[1].getAttribute('aria-pressed')==='true'?'1':'0',
   dir:rbnDescending?'desc':'asc',map:+rnGlobe,geometry:"web",mine:+rnOwn,focus:rnFocus,page:rnPage,size:40});
  const response=await fetch('/rbn-spots?'+args,{cache:'no-store'});
  if(!response.ok)throw Error();
  const data=await response.json();
  if(revision!==rbnRevision||!rbnPanel.open)return;
  rnRender(data);
 }catch{
  if(revision===rbnRevision)showRbnStatus(t('Spot RBN non disponibili'));
 }finally{if(revision===rbnRevision&&rbnPanel.open)rbnTimer=setTimeout(refreshRbn,15000);}
}
rbnPanel.addEventListener('toggle',()=>{
 if(rbnPanel.open&&dxDialog.open)dxDialog.open=false;
 updateRbnLayout(rbnInCw===true);
 if(rbnPanel.open)void refreshRbn();
 else{clearTimeout(rbnTimer);rbnRevision++;}
});
function changeRbnFilters(){
 rnPage=0;el('rbn-spots').scrollTop=0;el('rbn-tune-state').hidden=true;
 showRbnStatus('');
 rbnKey='';
 el('rbn-spots').replaceChildren();
 void refreshRbn();
}
for(const id of ["rbn-only-mc","rbn-only-eqsl"])el(id).onclick=()=>{const b=el(id);b.setAttribute("aria-pressed",String(b.getAttribute("aria-pressed")!=="true"));changeRbnFilters();};
for(const f of rnFilters)f.onchange=changeRbnFilters;
rbnDirection.onclick=()=>{
 rbnDescending=!rbnDescending;
 rbnDirection.textContent=rbnDescending?'↓':'↑';
 rbnDirection.setAttribute('aria-label',(rbnDescending?'Ordine decrescente':'Ordine crescente')+'. Inverti ordine');
 changeRbnFilters();
};
let dxRevision=0, dxTimer=0, dxRowsKey='';
let dxConfigKey='', dxEditing=false;
const dxSource=el('dx-source');
function dxConnectionState(connected,disconnected=false){
 const button=el('dx-connect');
 button.toggleAttribute('data-connected',connected);
 const caption=t(connected?'Connesso':disconnected?'Disconnesso':'Connetti');
 button.title=t(connected?'Disconnetti':'Connetti');
 if(button.textContent!==caption)button.textContent=caption;
}
function dxManualFields(){
 const manual=dxSource.value==='manual';
 el('dx-manual').hidden=!manual;
 el('dx-host').required=el('dx-port').required=manual;
}
async function updateDX(){
 if(!dxDialog.open)return;
 clearTimeout(dxTimer);
 const revision=++dxRevision;
 const query=new URLSearchParams({band:dxBand.value,mode:dxMode.value,minutes:el("dx-history").value});
 try{
  const response=await fetch('/dx-cluster?'+query,{cache:'no-store'});
  if(!response.ok)throw Error();
  const data=await response.json();
  if(revision!==dxRevision||!dxDialog.open)return;
  const configKey=JSON.stringify(data.config);
  if(!dxEditing&&configKey!==dxConfigKey){
   dxConfigKey=configKey;
   dxSource.value=data.config.source;
   el('dx-host').value=data.config.host;
   el('dx-port').value=data.config.port;
   dxManualFields();
  }
  for(const [select,values] of [[dxBand,data.bands],[dxMode,data.modes]]){
   if(select.options.length===1)values.forEach(value=>select.add(new Option(value==='—'?'Non indicato':value,value)));
  }
  el('dx-status').textContent=[data.node,t(data.status)].filter(Boolean).join(' · ');
  dxConnectionState(!dxEditing&&data.status==='Live'&&data.config.source===dxSource.value,!dxEditing&&data.paused);
  const key=JSON.stringify([data.spots,data.historyPending,data.historyError]);
  if(key!==dxRowsKey){
   dxRowsKey=key;
   const tbody=el('dx-rows');
   tbody.replaceChildren();
   for(const spot of data.spots){
    const row=tbody.insertRow();
    row.insertCell().textContent=spot.utc;
    row.insertCell().textContent=spot.call;
    const cell=row.insertCell();
    const frequency=(spot.hz/1e6).toFixed(6);
    if(spot.hz<=74800000){
     const tune=document.createElement('button');
     tune.type='button';tune.textContent=frequency;tune.onclick=()=>void tuneDX(spot,frequency);
     cell.append(tune);
    }else cell.textContent=frequency;
    for(const value of [spot.mode+(spot.estimated?'*':''),spot.spotter,spot.comment])row.insertCell().textContent=value;
   }
   el('dx-mode-note').hidden=!data.spots.some(spot=>spot.estimated);
   if(!data.spots.length){
    const empty=tbody.insertRow().insertCell();
    empty.colSpan=6;
    empty.textContent=data.historyPending?'Caricamento storico…':data.historyError?'Storico non disponibile':dxBand.value||dxMode.value?'Nessuno spot con questi filtri':'In attesa di spot';
   }
  }
 }catch(error){if(revision===dxRevision)el('dx-status').textContent='In attesa di aggiornare gli spot';}
 finally{if(revision===dxRevision&&dxDialog.open)dxTimer=setTimeout(updateDX,2000);}
}
async function tuneDX(spot,frequency){
 const mode=spot.mode==='—'?'':' · '+spot.mode+(spot.estimated?'*':'');
 if(!window.confirm('Sintonizzare '+spot.call+' a '+frequency+' MHz'+mode+'?'))return;
 try{
  const response=await fetch('/dx-tune',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({hz:spot.hz,call:spot.call,spotter:spot.spotter,utc:spot.utc})});
  el('dx-feedback').textContent=(await response.json()).message;
  if(response.ok)void refresh();
 }catch(error){el('dx-feedback').textContent='Sintonia DX non disponibile';}
}
el('dx-open').onclick=()=>{rbnPanel.open=false;dxDialog.open=true;updateRbnLayout(rbnInCw===true);dxDialog.scrollIntoView({block:'nearest'});};
dxDialog.ontoggle=()=>{
 if(dxDialog.open&&rbnPanel.open)rbnPanel.open=false;
 updateRbnLayout(rbnInCw===true);
 if(dxDialog.open)void updateDX();
 else{clearTimeout(dxTimer);dxRevision++;dxEditing=false;dxConfigKey='';}
};
for(const field of [dxSource,el('dx-host'),el('dx-port')]){
 field.oninput=()=>{dxEditing=true;dxManualFields();dxConnectionState(false);};
}
el('dx-source-form').onsubmit=event=>event.preventDefault();
el('dx-connect').onclick=async()=>{
 const button=el('dx-connect');
 const disconnect=button.hasAttribute('data-connected');
 if(!disconnect&&!el('dx-source-form').reportValidity())return;
 const payload=disconnect?{action:'disconnect'}:
  {source:dxSource.value,host:el('dx-host').value.trim(),port:Number(el('dx-port').value)};
 button.disabled=true;
 clearTimeout(dxTimer);
 dxRevision++;
 try{
  const response=await fetch('/dx-config',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify(payload)});
  const result=await response.json();
  el('dx-feedback').textContent=result.message?t(result.message):'';
  if(response.ok){dxConfigKey='';dxEditing=false;dxRowsKey='';}
 }catch(error){el('dx-feedback').textContent='Configurazione DX non disponibile';}
 finally{button.disabled=false;void updateDX();}
};
dxBand.onchange=dxMode.onchange=el("dx-history").onchange=()=>{dxRowsKey='';void updateDX();};
const globeDialog=el('ft8-globe');
let globeCamera=null, globeSelection=null, globeRevision=0;
const globeSvg=globeDialog.querySelector('svg');
let globeDrag=null, globeFrame=0;
let globePending=false, globeQueued=false, globeOptionsKey='';
const globeOption=el('globe-spot');
const globePoint=(x,y)=>[180+165*x,180+165*y];
function globeShape(svg,kind,attrs){
 const shape=document.createElementNS('http://www.w3.org/2000/svg',kind);
 for(const [key,value] of Object.entries(attrs))shape.setAttribute(key,value);
 svg.append(shape);return shape;
}
async function updateGlobe(){
 if(!globeDialog.open)return;
 if(!currentState?.ft8){globeDialog.close();return;}
 if(globePending){globeQueued=true;return;}
 globePending=true;
 const revision=++globeRevision;
 const query=new URLSearchParams({cq:cqOnly?'1':'0'});
 if(el('globe-links').checked)query.set('links','1');
 if(globeCamera)query.set('view',globeCamera.join(','));
 if(globeSelection!==null)query.set('pick',globeSelection);
 try{
  const response=await fetch('/ft8-globe?'+query,{cache:'no-store'});
  if(!response.ok)throw Error();
  const map=await response.json();
  if(revision!==globeRevision||!globeDialog.open)return;
  if(!globeCamera&&!globeQueued)globeCamera=map.view;
  const svg=globeSvg;
  svg.replaceChildren();
  globeShape(svg,'circle',{cx:180,cy:180,r:165,fill:map.colors.sea,stroke:map.colors.rim});
  for(const ring of map.land){
   globeShape(svg,'polygon',{points:ring.map(([x,y])=>globePoint(x,y).join(',')).join(' '),fill:map.colors.land});
  }
  for(const [key,color,width] of [['grid',map.colors.grid,.65],['coast',map.colors.coast,1.35],
                                  ['connections','#adff83',1.45],['route','#dcffb8',2.4]]){
   const d=map[key].map(([x,y,a,b])=>'M'+globePoint(x,y).join(',')+'L'+globePoint(a,b).join(',')).join(' ');
   globeShape(svg,'path',{d,stroke:color,'stroke-width':width,fill:'none'});
  }
  if(map.home){
   const [cx,cy]=globePoint(...map.home);
   const dot=globeShape(svg,'circle',{cx,cy,r:5,fill:'#ffcd74'});
   globeShape(dot,'title',{}).textContent=map.locator;
  }
  const optionsKey=JSON.stringify(map.spots.map(({index,call,grid})=>[index,call,grid]));
  if(optionsKey!==globeOptionsKey){
   globeOptionsKey=optionsKey;
   globeOption.replaceChildren(new Option('Seleziona uno spot',''),
    ...map.spots.map(({index,call,grid})=>new Option(call+' · '+grid,String(index))));
  }
  for(const spot of map.spots){
   const [cx,cy]=globePoint(spot.x,spot.y);
   const dot=globeShape(svg,'g',{'data-spot':spot.index});
   globeShape(dot,'circle',{cx,cy,r:spot.index===map.pick?9:7,
    fill:spot.cq?'#6effad':'#87d9ff',stroke:'#082032'});
   if(spot.flag)globeShape(dot,'image',{x:cx-6,y:cy-4,width:12,height:8,href:'data:image/png;base64,'+spot.flag});
   globeShape(dot,'title',{}).textContent=spot.call+' · '+spot.grid;
  }
  globeOption.value=map.pick??'';
  const spot=map.spots.find(item=>item.index===map.pick);
  const detail=el('globe-detail');
  detail.textContent=spot?[spot.call,spot.grid,spot.country,(spot.utc||'—')+' UTC',spot.db+' dB',
    spot.km==null?'':spot.km+' km'].filter(Boolean).join(' · '):'';
  if(spot?.flag){
   const img=new Image(24,16);
   img.src='data:image/png;base64,'+spot.flag;img.alt='';
   img.style.marginRight='.45rem';img.style.verticalAlign='middle';
   detail.prepend(img);
  }
  el('globe-summary').textContent=(map.slot?map.slot+' UTC · ':'')+
    (map.count?map.spots.length+'/'+map.count+' spot visibili':'Nessuno spot con locator nello slot')+
    (cqOnly?' · Solo CQ':'')+(el('globe-links').checked&&!map.locator?' · Imposta il locator per vedere i collegamenti':'');
 }catch(error){if(revision===globeRevision)el('globe-summary').textContent='Globo FT8 non disponibile';}
 finally{
  globePending=false;
  if(globeQueued){globeQueued=false;void updateGlobe();}
 }
}
function selectGlobeSpot(index){
 globeSelection=index;
 void updateGlobe();
}
globeOption.onchange=()=>selectGlobeSpot(globeOption.value===''?null:Number(globeOption.value));
function rotateGlobe([lat,lon],deltaLat,deltaLon){
 return [Math.max(-90,Math.min(90,lat+deltaLat)),((lon+deltaLon+540)%360)-180];
}
globeSvg.onpointerdown=event=>{
 if(!globeCamera||globeDrag||event.button!==0)return;
 const extent=globeSvg.getBoundingClientRect();
 const x=(event.clientX-extent.left)/extent.width-.5, y=(event.clientY-extent.top)/extent.height-.5;
 if(Math.hypot(x,y)>165/360)return;
 const dot=event.target.closest('[data-spot]');
 globeDrag={id:event.pointerId,x:event.clientX,y:event.clientY,camera:globeCamera,
  degrees:180/extent.width,spot:dot?Number(dot.dataset.spot):null,moved:false};
 globeSvg.setPointerCapture(event.pointerId);
};
globeSvg.onpointermove=event=>{
 if(globeDrag?.id!==event.pointerId)return;
 const dx=event.clientX-globeDrag.x,dy=event.clientY-globeDrag.y;
 if(!globeDrag.moved&&Math.hypot(dx,dy)<5)return;
 globeDrag.moved=true;
 globeSvg.classList.add('dragging');
 globeCamera=rotateGlobe(globeDrag.camera,dy*globeDrag.degrees,-dx*globeDrag.degrees);
 if(!globeFrame)globeFrame=setTimeout(()=>{globeFrame=0;void updateGlobe();},32);
};
function endGlobeDrag(event){
 if(globeDrag?.id!==event.pointerId)return;
 if(event.type==='pointerup'){
  globeSvg.onpointermove(event);
  if(!globeDrag.moved&&globeDrag.spot!==null)selectGlobeSpot(globeDrag.spot);
 }
 globeDrag=null;
 globeSvg.classList.remove('dragging');
}
globeSvg.onpointerup=globeSvg.onpointercancel=globeSvg.onlostpointercapture=endGlobeDrag;
el('rx-mini-log').onclick=()=>location.assign('/mini-log');
el('globe-open').onclick=()=>{globeCamera=null;globeSelection=null;globeDialog.showModal();void updateGlobe();};
el('globe-close').onclick=()=>globeDialog.close();
el('globe-center').onclick=()=>{globeCamera=null;void updateGlobe();};
el('globe-links').onchange=()=>{
 if(el('globe-links').checked)globeCamera=null;
 void updateGlobe();
};
globeDialog.querySelectorAll('[data-globe]').forEach(button=>button.onclick=()=>{
 const [lat,lon]=button.dataset.globe.split(',').map(Number);
 globeCamera=rotateGlobe(globeCamera||[0,0],lat,lon);
 void updateGlobe();
});
let cqOnly=false;
const isCQ=record=>/^CQ(?:\s|$)/.test(record[3]);
function toggleOnlyCQ(){
 cqOnly=!cqOnly;
 el('cq-only').setAttribute('aria-pressed',String(cqOnly));
 el('globe-cq-only').setAttribute('aria-pressed',String(cqOnly));
 if(currentState)renderMessages(currentState);
}
el('cq-only').onclick=el('globe-cq-only').onclick=toggleOnlyCQ;
const countryNames=new Intl.DisplayNames([uiLocale],{type:'region',fallback:'none'});
const txForm=el('ft8-tx-form'), txMessage=el('ft8-tx-message');
const myCall=el('ft8-mycall');
const txReport=el('ft8-report');
const txTone=el('ft8-tx-tone'), followCQTone=el('ft8-follow-tone');
const txCallPattern=/^(?=.*[A-Z])(?=.*[0-9])[A-Z0-9]+(?:\/[A-Z0-9]+)?$/;
let replyFromCQ=false, receivedCQTone=null, manualTone=txTone.value, editingCall=false, savingCall=false;
let qso=null, pendingCQ=null;
let ft8Chat=null, ft8ChatRevision='';
function beginFt8Chat(other,slot,initial,initialTone){
 const own=myCall.value.trim().toUpperCase(), hz=currentState?.rfHz??currentState?.hz;
 if(!own||!hz)return;
 const from=Date.parse(utcForSlot(slot)+'Z')/1000;
 ft8Chat={own,other,hz,from,initial,initialTone,until:null};
 ft8ChatRevision='';
}
function ft8ChatCalls(text){
 return text.trim().split(/\s+/).slice(0,2).map(word=>word.replace(/^<([^<>]+)>$/,'$1').toUpperCase());
}
function showFt8Chat(state){
 if(!state.ft8||!ft8Chat)return;
 const session=ft8Chat;
 if(!session.other&&qso?.other&&qso.own===session.own)session.other=qso.other;
 const valid=row=>row.hz===session.hz && row.slot>=session.from &&
   (session.until===null||row.slot<=session.until);
 const isTx=row=>{
  const [to,from]=ft8ChatCalls(row.text);
  return valid(row)&&from===session.own&&(to==='CQ'||to===session.other);
 };
 const outgoing=(state.ft8RecentTx||[]).filter(isTx);
 const close=outgoing.find(row=>/\s73$/.test(row.text));
 if(close&&session.until===null)session.until=close.slot;
 const incoming=(state.ft8RecentRx||[]).filter(row=>{
  const [to,from]=ft8ChatCalls(row.text);
  return valid(row)&&to===session.own&&session.other&&from===session.other;
 });
 const lines=[
  ...(session.initial&&!incoming.some(row=>row.slot===session.from&&row.text===session.initial)?
   [{slot:session.from,text:session.initial,tone:session.initialTone,direction:'RX'}]:[]),
  ...incoming.map(row=>({...row,direction:'RX'})),
  ...outgoing.map(row=>({...row,direction:'TX'}))
 ].sort((a,b)=>a.slot-b.slot);
 const key=JSON.stringify([session.other,lines]);
 if(key===ft8ChatRevision)return;
 ft8ChatRevision=key;
 el('ft8-chat-title').textContent='Conversazione QSO'+(session.other?' · '+session.other:'');
 el('ft8-chat-empty').hidden=lines.length>0;
 el('ft8-chat-empty').textContent='In attesa di messaggi del QSO.';
 const rows=el('ft8-chat-rows');
 rows.replaceChildren(...lines.map(line=>{
  const row=document.createElement('div'), label=document.createElement('strong');
  const time=document.createElement('time'), text=document.createElement('span');
  row.className='ft8-chat-row';row.toggleAttribute('data-tx',line.direction==='TX');
  time.dateTime=new Date(line.slot*1000).toISOString();
  time.textContent=time.dateTime.slice(11,19)+' UTC';
  label.textContent=line.direction;text.textContent=line.text;
  const tone=document.createElement('span');
  tone.className='ft8-chat-tone';
  tone.textContent=Number.isFinite(line.tone)?line.tone+' Hz':'—';
  row.append(time,label,tone,text);
  return row;
 }));
 rows.scrollTop=rows.scrollHeight;
}
function parseReport(value){
 return /^[-+]?\d+$/.test(String(value).trim())?Number(value):null;
}
function validReport(value){
 return Number.isInteger(value)&&value>=Number(txReport.min)&&value<=Number(txReport.max);
}
function signedReport(value){
 return (value<0?'-':'+')+String(Math.abs(value)).padStart(2,'0');
}
function useDecodedReport(value){
 const db=parseReport(value), status=el('ft8-report-source');
 txReport.value=validReport(db)?db:'';
 status.textContent=db===null?'SNR non disponibile.':
  validReport(db)?'SNR decodificato: '+signedReport(db)+' dB':
  'SNR decodificato: '+signedReport(db)+' dB, fuori intervallo per il rapporto FT8.';
}
function slotParity(slot){
 if(!/^\d{2}:\d{2}:(00|15|30|45)$/.test(slot||''))return '';
 return Number(slot.slice(-2))%30===0?'even':'odd';
}
function utcForSlot(slot){
 const current=new Date(currentState?.utc||Date.now());
 if(!slotParity(slot))return current.toISOString().slice(0,19);
 const candidate=new Date(current.toISOString().slice(0,11)+slot+'Z');
 if(candidate-current>43200000)candidate.setUTCDate(candidate.getUTCDate()-1);
 if(current-candidate>43200000)candidate.setUTCDate(candidate.getUTCDate()+1);
 return candidate.toISOString().slice(0,19);
}
function decodedGrid(word){
 return /^[A-R]{2}[0-9]{2}(?:[A-X]{2})?$/.test(word||'')&&word!=='RR73'?word:'';
}
function qsoResponse(stage,tail){
 if(stage==='waitLocator'&&decodedGrid(tail))return ['waitAck','report'];
 if(['waitAck','waitReport','waitFinal'].includes(stage)&&/^R[+-][0-9]{2}$/.test(tail))return ['wait73','RR73'];
 if(stage==='waitReport'&&/^[+-][0-9]{2}$/.test(tail))return ['waitFinal','ackReport'];
 if(stage==='waitFinal'&&['RRR','RR73'].includes(tail))return ['done','73'];
 if((stage==='wait73'||stage==='waitFinal')&&tail==='73')return ['done',null];
 return null;
}
function nextQSO(session,state){
 const received=slotParity(state.slot);
 if(!received||received===session.parity||state.slot===session.lastSlot)return null;
 for(const row of state.messages){
  const [to,from,tail,...extra]=row[3].trim().split(/\s+/).map(word=>word.replace(/^<([^<>]+)>$/,'$1'));
  if(extra.length||to!==session.own||!txCallPattern.test(from)||from===session.own||
     (session.other&&from!==session.other))continue;
  const transition=qsoResponse(session.stage,tail);
  if(transition)return {other:from,stage:transition[0],message:transition[1],db:row[0],tail};
 }
 return null;
}
function stopQSO(message=''){
 qso=null;pendingCQ=null;
 el('ft8-qso-status').textContent=message;
 el('ft8-auto-log-status').textContent='';
}
function startQSO(other,parity,slot,grid=''){
 if(!el('ft8-auto-qso').checked||!txMessage.value||!parity)return;
 qso={own:myCall.value.trim().toUpperCase(),other,parity,lastSlot:slot,grid,received:'',
      start:utcForSlot(other?slot:null), hz:currentState?.rfHz??currentState?.hz,
      stage:other?'waitReport':'waitLocator'};
 el('ft8-qso-status').textContent=other?'In attesa del rapporto di '+other:'In attesa di una risposta al CQ';
}
function advanceQSO(state){
 if(!qso||qso.stage==='done'||!el('ft8-auto-qso').checked)return;
 if(!state.ft8||state.mode!=='PKTUSB'){
  stopQSO('QSO interrotto: modo FT8 non attivo.');
  return;
 }
 const next=nextQSO(qso,state);
 if(!next)return;
 Object.assign(qso,{other:next.other,stage:next.stage,lastSlot:state.slot});
 const grid=decodedGrid(next.tail);
 if(grid)qso.grid=grid;
 if(/^R?[+-][0-9]{2}$/.test(next.tail))qso.received=next.tail.replace(/^R/,'');
 el('ft8-othercall').value=next.other;
 if(next.message){
  if(next.message==='report'||next.message==='ackReport')useDecodedReport(next.db);
  generateTxMessages(true);
  const index={report:2,ackReport:3,RR73:4,'73':5}[next.message];
  txMessage.selectedIndex=index;
  updateTxButtons();
 }
 el('ft8-qso-status').textContent=next.stage==='done'?
  (next.message?'73 pronto per '+next.other:'73 ricevuto da '+next.other+' · QSO concluso'):
  'Risposta pronta per '+next.other+' · RX '+state.slot+' UTC';
}
el('ft8-auto-qso').onchange=()=>{
 if(!el('ft8-auto-qso').checked)stopQSO('Avanzamento disattivato.');
 else if(replyFromCQ&&el('ft8-othercall').value&&txMessage.value)
  startQSO(el('ft8-othercall').value,el('ft8-tx-parity').value,currentState?.slot);
 else if(txMessage.selectedIndex===0)startQSO('',el('ft8-tx-parity').value,currentState?.slot);
};
el('ft8-tx-parity').onchange=()=>{if(qso)stopQSO('Slot modificato. Seleziona un CQ o genera una nuova chiamata.');};
function reportTxFor(contact,recent){
 const after=Date.parse(contact.start+'Z')/1000;
 return [...recent].reverse().find(tx=>{
  if(!(tx.slot>=after)||tx.hz!==contact.hz)return false;
  const [to,from,report,...extra]=tx.text.split(/\s+/).map(word=>word.replace(/^<([^<>]+)>$/,'$1'));
  return to===contact.other&&from===contact.own&&/^R?[+-][0-9]{2}$/.test(report)&&!extra.length;
 });
}
async function maybeAutoLog(state){
 const contact=qso, status=el('ft8-auto-log-status');
 if(!el('ft8-auto-log').checked||contact?.stage!=='done'||!contact.received||contact.logging||contact.logged)return;
 const tx=reportTxFor(contact,state.ft8RecentTx||[]);
 if(!tx){status.textContent='Log auto in attesa di un rapporto trasmesso.';return;}
 if(Date.now()<(contact.retryLogAt||0))return;
 contact.logging=true;
 try{
  const response=await fetch('/ft8-log',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({auto:true,txSlot:tx.slot,call:contact.other,start:contact.start,
    hz:contact.hz,grid:contact.grid,received:contact.received})});
  const result=await response.json();
  if(!response.ok)throw Error(result.message);
  contact.logged=true;
  if(qso===contact)status.textContent=result.message;
 }catch(error){
  contact.retryLogAt=Date.now()+10000;
  if(qso===contact)status.textContent=error.message||'Log auto non riuscito.';
 }finally{contact.logging=false;}
}
el('ft8-auto-log').onchange=()=>{
 if(el('ft8-auto-log').checked&&currentState)void maybeAutoLog(currentState);
 else el('ft8-auto-log-status').textContent='';
};
function validTxTone(value){
 return !!currentState?.ft8TxToneLimits&&Number.isInteger(value)&&value>=Number(txTone.min)&&value<=Number(txTone.max);
}
function updateTxTone(){
 const automatic=followCQTone.checked;
 txTone.readOnly=automatic&&!currentState?.ft8TxBusy;
 el('waterfall').toggleAttribute('data-tx-tone',!!currentState?.ft8&&!automatic);
 if(automatic){
  if(receivedCQTone!==null)txTone.value=validTxTone(receivedCQTone)?receivedCQTone:'';
  el('ft8-tone-note').textContent=receivedCQTone===null?'Seleziona un CQ per acquisire il suo tono audio.':
   validTxTone(receivedCQTone)?'Tono del CQ: '+receivedCQTone+' Hz':
   'Tono CQ fuori intervallo. Disattiva il flag o scegli un tono suggerito.';
 }else{
  txTone.value=manualTone;
  el('ft8-tone-note').textContent='Digita il tono o clicca sul waterfall ('+txTone.min+'–'+txTone.max+' Hz).';
 }
 updateTxButtons();
}
followCQTone.onchange=()=>{
 if(!followCQTone.checked&&validTxTone(Number(txTone.value)))manualTone=txTone.value;
 updateTxTone();
 if(followCQTone.checked)void setWaitingTone(Number(txTone.value));
};
async function setWaitingTone(tone){
 if(!validTxTone(tone)||currentState?.transmitting)return false;
 if(!currentState?.ft8TxBusy)return true;
 const status=el('ft8-tx-result');
 try{
  const response=await fetch('/ft8-tx',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({action:'tone',tone})});
  const result=await response.json();
  status.textContent=result.message;
  if(!response.ok && validTxTone(currentState?.ft8TxTone)){
   manualTone=String(currentState.ft8TxTone);
   updateTxTone();
  }
  return response.ok;
 }catch(error){status.textContent='Tono TX non aggiornato.';return false;}
}
let suggestedFt8Tone=null;
let faLoaded=false;
async function faAction(action){
 const state=currentState;
 const result=el('fa-result');
 if(action==='start'&&!confirm('Avviare una sessione FT8 automatica con trasmissione RF?'))return;
 try{
  const payload={action,autoCQ:el('fa-cq').checked,hunt:el('fa-hunt').checked,maxCQ:Number(el('fa-max').value),retry:Number(el('fa-retry').value),tone:Number(txTone.value),parity:el('ft8-tx-parity').value};
  const response=await fetch('/ft8-auto',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const data=await response.json();result.textContent=data.message;
 }catch{result.textContent='Operazione non disponibile';}
}
for(const action of ['configure','simulate','start','stop'])el('fa-'+action).onclick=()=>faAction(action);
function showFt8Automation(s){
 const a=s.ft8Automation, settings=s.ft8AutoSettings;
 if(!faLoaded&&settings){el('fa-cq').checked=settings.autoCQ;el('fa-hunt').checked=settings.hunt;el('fa-max').value=settings.maxCQ;el('fa-retry').value=settings.retry;faLoaded=true;}
 el('fa-start').disabled=!s.ft8TxEnabled||s.ft8TxBusy||s.transmitting;
 el('fa-simulate').disabled=!!s.ft8TxEnabled||s.ft8TxBusy||s.transmitting;
 el('fa-stop').disabled=!s.ft8TxBusy;
 el('fa-status').textContent=[a?.simulation?'Simulazione RX':null,a?.status,a?.nextSlot?'Slot '+a.nextSlot+' UTC':null,'QSO '+(a?.count||0)+' / '+(s.ft8AutoTotal||0)+' totali','Invii '+(a?.attempts||0)+' / '+(settings?.retry||3),'CQ '+(a?.cqAttempts||0)+' / '+(settings?.maxCQ||10)].filter(Boolean).join(' · ');
 el('fa-queue').textContent='Coda QSO: '+(a?.queue?.join(', ')||'—')+' · Accodati: '+(a?.queued?.join(', ')||'—')+' · Retry eseguiti: '+(a?.retries||0);
 el('fa-chat').textContent=(a?.chat||[]).map(r=>r.utc+' '+r.direction+' '+r.tone+' Hz · '+r.message).join('\n');
}
function drawFt8TxMarker(){
 const automation=currentState?.ft8Automation;
 const autoActive=automation&&(currentState?.ft8TxBusy||automation.simulation);
 const tone=Number(autoActive?automation.settings.tone:txTone.value), marker=el('ft8-tx-marker');
 const rx=el('ft8-rx-marker'), rxTone=autoActive?(automation.rxTone||automation.lastRxTone):(receivedCQTone||currentState?.ft8RxTone);
 rx.hidden=!(currentState?.ft8&&Number.isFinite(rxTone)&&rxTone>0&&rxTone<=audioWidth);
 if(!rx.hidden)rx.style.left=(100*rxTone/audioWidth)+'%';
 marker.hidden=!(currentState?.ft8&&currentState.mode==='PKTUSB'&&validTxTone(tone));
 if(!marker.hidden)marker.style.left=(100*tone/audioWidth)+'%';
}
function showFt8TonePreview(){
 const marker=el('ft8-tone-preview'), item=suggestedFt8Tone;
 marker.hidden=!(item&&currentState?.ft8&&item.hz===(currentState.rfHz??currentState.hz)&&
  item.parity===el('ft8-tx-parity').value);
 if(!marker.hidden)marker.style.left=(100*item.tone/audioWidth)+'%';
}
el('ft8-tone-suggest').onclick=async()=>{
 const status=el('ft8-tone-suggestion'), apply=el('ft8-tone-apply');
 const parity=el('ft8-tx-parity').value;
 apply.hidden=true;suggestedFt8Tone=null;showFt8TonePreview();
 try{
  const response=await fetch('/ft8-tone-suggest?parity='+encodeURIComponent(parity),{cache:'no-store'});
  if(!response.ok)throw Error();
  const result=await response.json();
  status.textContent=result.message;
  if(validTxTone(result.tone)){
   suggestedFt8Tone=result;showFt8TonePreview();
   apply.textContent='Usa '+result.tone+' Hz';
   apply.hidden=false;
  }
 }catch(error){status.textContent='Analisi del tono non disponibile.';}
};
el('ft8-tone-apply').onclick=async()=>{
 const item=suggestedFt8Tone, status=el('ft8-tone-suggestion'), apply=el('ft8-tone-apply');
 const matches=()=>item&&item===suggestedFt8Tone&&item.hz===(currentState?.rfHz??currentState?.hz)&&
   item.parity===el('ft8-tx-parity').value;
 if(!matches()){status.textContent='Chiedi un nuovo suggerimento.';apply.hidden=true;return;}
 if(currentState?.transmitting){status.textContent='Attendi il ritorno in RX.';return;}
 apply.disabled=true;
 try{
  const response=await fetch('/ft8-tone-suggest?check='+item.tone,{cache:'no-store'});
  if(!response.ok)throw Error();
  const check=await response.json();
  if(!matches()||check.hz!==item.hz){status.textContent='Frequenza cambiata. Chiedi un nuovo suggerimento.';return;}
  if(!check.clear){status.textContent=check.message;return;}
  if(currentState?.transmitting||!await setWaitingTone(item.tone)){
   status.textContent='Tono non aggiornato. Riprova in RX.';return;
  }
  followCQTone.checked=false;
  manualTone=String(item.tone);
  txTone.value=manualTone;
  suggestedFt8Tone=null;
  updateTxTone();
  drawFt8TxMarker();
  status.textContent='Tono TX selezionato: '+item.tone+' Hz';
  apply.hidden=true;
 }catch(error){status.textContent='Controllo dello spettro non disponibile.';}
 finally{apply.disabled=false;}
};
txTone.oninput=()=>{
 if(currentState?.ft8TxBusy)followCQTone.checked=false;
 manualTone=txTone.value;
 updateTxButtons();
};
txTone.onchange=()=>{void setWaitingTone(Number(txTone.value));};
function renderTxChoices(){
 const choices=el('ft8-tx-choices');
 const options=Array.from(txMessage.options);
 if(choices.children.length!==options.length||options.some((option,i)=>choices.children[i].textContent!==option.textContent)){
  choices.replaceChildren(...options.map((option,i)=>{
   const button=document.createElement('button');
   button.type='button';
   button.textContent=option.textContent;
   button.onclick=()=>{
    txMessage.selectedIndex=i;
    updateTxButtons();
   };
   return button;
  }));
 }
 options.forEach((option,i)=>{
  const button=choices.children[i];
  button.disabled=option.disabled;
  button.setAttribute('aria-pressed',String(i===txMessage.selectedIndex));
 });
}
function updateTxButtons(){
 const nextSlot=el('ft8-tx-next-slot'), slot=currentState?.ft8TxNextSlot;
 nextSlot.hidden=!slot;
 const activeTone=currentState?.ft8TxTone;
 nextSlot.textContent=slot?'Prossimo slot TX · '+slot+' UTC'+(activeTone?' · '+activeTone+' Hz':''):'';
 renderTxChoices();
 const other=el('ft8-othercall').value.trim().toUpperCase();
 const title=other?'FT8 TX · '+t('Rispondi a')+' '+other:'FT8 TX';
 if(el('ft8-tx-title').textContent!==title)el('ft8-tx-title').textContent=title;
 const enabled=!!currentState?.ft8TxEnabled;
 const arm=el('ft8-tx-enable');
 arm.setAttribute('aria-pressed',String(enabled));
 arm.textContent=enabled?'Disabilita TX RF':'Abilita TX RF';
 el('ft8-tx-guide').textContent=enabled?
  'Seleziona un messaggio e lo slot UTC, poi premi Avvia TX e conferma.':
  'Attiva il TX RF per abilitare Avvia TX.';
 const busy=!!currentState?.ft8TxBusy;
 const tone=Number(txTone.value), valid=validTxTone(tone);
 const ready=!!txMessage.value&&valid;
 showFt8TonePreview();
 drawFt8TxMarker();
 const send=el('ft8-tx-send');
 const onAir=busy&&!!currentState.transmitting;
 txTone.readOnly=onAir||(followCQTone.checked&&!busy);
 followCQTone.disabled=onAir;
 send.toggleAttribute('data-wait',busy&&!onAir);
 send.toggleAttribute('data-on-air',onAir);
 send.textContent=onAir?'ON AIR':busy?'TX WAIT':enabled?'Avvia TX':'TX RF spento';
 send.disabled=busy||(enabled&&!ready);
 el('ft8-tx-stop').disabled=!enabled||!busy;
 el('ft8-tx-wav').disabled=!ready;
 el('ft8-tx-note').textContent=enabled?(currentState.ft8Tx||'TX RF disponibile'):
    'TX RF disattivato. Puoi generare i messaggi e scaricare il WAV.';
}
function generateTxMessages(reply=false){
 const own=el('ft8-mycall').value.trim().toUpperCase(), other=el('ft8-othercall').value.trim().toUpperCase();
 const locator=(currentState?.locator||'').slice(0,4);
 const status=el('ft8-tx-result');
 txMessage.replaceChildren();
 if(!txCallPattern.test(own)||(other&&!txCallPattern.test(other))||other===own||!(/^[A-R]{2}[0-9]{2}$/.test(locator))){
  status.textContent='Controlla i nominativi e imposta il locator FT8.';
  updateTxButtons();return;
 }
 const db=parseReport(txReport.value), report=validReport(db)?signedReport(db):null;
 const messages=['CQ '+own+' '+locator];
 if(other)messages.push(...[locator,report,report&&'R'+report,'RR73','73'].map(tail=>tail&&other+' '+own+' '+tail));
 for(const message of messages){
  const option=new Option(message||'Rapporto non disponibile',message||'');
  option.disabled=!message;
  txMessage.add(option);
 }
 if(reply&&other)txMessage.selectedIndex=1;
 status.textContent='';updateTxButtons();
}
txForm.onsubmit=event=>{
 event.preventDefault();
 generateTxMessages(replyFromCQ);
 if(txMessage.selectedIndex===0&&txMessage.value)
  startQSO('',el('ft8-tx-parity').value,currentState?.slot);
};
function cqCaller(message){
 const words=message.trim().split(/\s+/);
 if(words.shift()!=='CQ')return '';
 if(/^(?:[A-Z]{1,4}|[0-9]{3})$/.test(words[0]))words.shift();
 const call=(words[0]||'').replace(/^<([^<>]+)>$/,'$1');
 return call.length<=11&&txCallPattern.test(call)&&!/^[A-R]{2}[0-9]{2}$/.test(call)?call:'';
}
function workedLink(link,call,state){
 const worked=state?.ft8WorkedToday;
 const known=!!call&&!!worked&&Object.hasOwn(worked,call);
 link.hidden=!known;
 if(!known)return false;
 const when=worked[call];
 link.href='/mini-log?call='+encodeURIComponent(call);
 link.textContent='Già collegato oggi';
 link.title='Già collegato su questa banda'+(/^\d{4,6}$/.test(when)?' alle '+when.slice(0,2)+':'+when.slice(2,4)+' UTC':'');
 return true;
}
function primeFt8Peer(call){
 const hz=currentState?.rfHz??currentState?.hz;
 if(!currentState?.ft8||!hz)return;
 void fetch('/ft8-peer',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({call,hz,tone:receivedCQTone})}).catch(()=>{});
}
function prepareCQ(call,slot,tone,db,grid='',directed=null){
 if(directed&&(currentState?.ft8TxBusy||currentState?.transmitting)){
  el('ft8-tx-panel').open=true;
  el('ft8-tx-result').textContent='Attendi la fine della sequenza o premi Annulla TX.';
  return;
 }
 stopQSO();
 replyFromCQ=true;
 receivedCQTone=Number(tone);
 useDecodedReport(db);
 el('ft8-othercall').value=call;
 primeFt8Peer(call);
 const incoming=currentState?.messages.find(row=>cqCaller(row[3])===call&&String(row[2])===String(tone));
 beginFt8Chat(call,slot,directed?.text??incoming?.[3],Number(tone));
 if(currentState)showFt8Chat(currentState);
 workedLink(el('ft8-worked-warning'),call,currentState);
 const seconds=slot?.slice(-2);
 if(['00','15','30','45'].includes(seconds)){
  el('ft8-tx-parity').value=Number(seconds)%30===0?'odd':'even';
 }
 const panel=el('ft8-tx-panel');
 panel.open=true;
 updateTxTone();
 generateTxMessages(true);
 if(directed){
  const [stage,message]=directed.transition;
  txMessage.selectedIndex=message?{report:2,ackReport:3,RR73:4,'73':5}[message]:-1;
  startQSO(call,el('ft8-tx-parity').value,slot,grid);
  if(qso){
   qso.stage=stage;
   if(/^R?[+-][0-9]{2}$/.test(directed.tail))qso.received=directed.tail.replace(/^R/,'');
  }
  el('ft8-qso-status').textContent=message&&txMessage.value?'Pronto · '+txMessage.value:message?'Controlla nominativo, locator e rapporto.':'73 ricevuto · QSO concluso';
  updateTxButtons();
 }else if(txMessage.value)startQSO(call,el('ft8-tx-parity').value,slot,grid);
 else pendingCQ={call,slot,grid};
 panel.scrollIntoView({block:'nearest'});
 if(!el('ft8-mycall').value.trim())el('ft8-mycall').focus();
 else el('ft8-tx-choices').querySelector('[aria-pressed=true]')?.focus();
 if(directed&&txMessage.value&&slot===currentState?.slot&&canStartDirectedTx(currentState))
  void ft8TxAction('send',true);
}
for(const id of ['ft8-mycall','ft8-othercall','ft8-report']){
 el(id).oninput=()=>{
  if(id==='ft8-othercall'){replyFromCQ=false;stopQSO();workedLink(el('ft8-worked-warning'),el(id).value.trim().toUpperCase(),currentState);}
  if(id==='ft8-mycall'&&qso)stopQSO();
  if(id==='ft8-report')el('ft8-report-source').textContent=txReport.value?'Rapporto manuale.':'';
  txMessage.replaceChildren();updateTxButtons();
 };
}
el('ft8-othercall').onchange=event=>primeFt8Peer(event.target.value.trim().toUpperCase());
myCall.onkeydown=event=>{if(event.key==='Enter'){event.preventDefault();myCall.blur();}};
myCall.addEventListener('input',()=>{
 const uppercase=myCall.value.toUpperCase();
 if(myCall.value!==uppercase)myCall.value=uppercase;
 editingCall=true;
 el('ft8-mycall-status').textContent='';
});
myCall.onchange=async()=>{
 const call=myCall.value.trim().toUpperCase(), status=el('ft8-mycall-status');
 myCall.value=call;
 if(savingCall)return;
 savingCall=true;
 try{
  const response=await fetch('/ft8-callsign',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({callsign:call})});
  const result=await response.json();
  if(!response.ok)throw Error(result.message);
  if(currentState)currentState.callsign=result.callsign;
  if(myCall.value===call){
   editingCall=false;
   status.textContent=call?'Salvato':'Rimosso';
   if(replyFromCQ){
    generateTxMessages(true);
    if(pendingCQ&&txMessage.value){
     startQSO(pendingCQ.call,el('ft8-tx-parity').value,pendingCQ.slot,pendingCQ.grid);
     pendingCQ=null;
    }
   }
  }
 }catch(error){status.textContent=error.message||'Salvataggio non riuscito';}
 finally{
  savingCall=false;
  if(myCall.value!==call&&document.activeElement!==myCall)void myCall.onchange();
 }
};
function canStartDirectedTx(state){
 return state?.ft8&&state.mode==='PKTUSB'&&state.ft8TxEnabled&&!state.ft8TxBusy&&
  !state.ft8TxNextSlot&&!state.transmitting&&el('ft8-auto-tx').checked;
}
async function ft8TxAction(action,fromDirectedClick=false){
 if(fromDirectedClick&&(action!=='send'||!canStartDirectedTx(currentState)))return;
 const status=el('ft8-tx-result'), text=txMessage.value, tone=Number(el('ft8-tx-tone').value);
 if(action!=='stop'&&(!text||!txForm.reportValidity()))return;
 const repeat=el('ft8-repeat').checked&&!/\s(?:RRR|RR73|73)$/.test(text);
 const auto=el('ft8-auto-tx').checked&&!/\s(?:RRR|73)$/.test(text);
 if(action==='send'&&!fromDirectedClick&&!window.confirm((auto?'Confermi TX automatico per questo QSO su ':repeat?'Confermi fino a 3 invii FT8 su ':'Trasmettere uno slot FT8 su ')+formatVfo(currentState.hz)+' MHz?'))return;
 try{
  const response=await fetch('/ft8-tx',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({action,text,tone,hz:currentState.hz,parity:el('ft8-tx-parity').value,repeat,auto})});
  if(response.ok&&action==='wav'){
   const url=URL.createObjectURL(await response.blob()), link=document.createElement('a');
   link.href=url;link.download='ft8-tx.wav';link.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
   status.textContent='WAV FT8 pronto.';
  }else{
   status.textContent=(await response.json()).message;
   if(response.ok&&action==='send'){
    const [recipient]=ft8ChatCalls(text);
    const other=recipient==='CQ'?'':recipient;
    const hz=currentState?.rfHz??currentState?.hz;
    if(!ft8Chat||ft8Chat.until!==null||ft8Chat.other!==other||ft8Chat.hz!==hz)
     beginFt8Chat(other,null);
   }
   await refresh();
  }
 }catch(error){status.textContent='Operazione FT8 non completata.';}
}
el('ft8-tx-wav').onclick=()=>ft8TxAction('wav');
el('ft8-tx-enable').onclick=async()=>{
 const button=el('ft8-tx-enable'), status=el('ft8-tx-result');
 button.disabled=true;
 try{
  const action=currentState?.ft8TxEnabled?'disable':'enable';
  const response=await fetch('/ft8-tx',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({action})});
  const result=await response.json();
  status.textContent=result.message;
  if(response.ok&&currentState){currentState.ft8TxEnabled=result.enabled;updateTxButtons();}
  await refresh();
 }catch(error){status.textContent='Impostazione TX RF non riuscita.';}
 finally{button.disabled=false;}
};
el('ft8-tx-send').onclick=()=>{
 if(!currentState?.ft8TxEnabled){
  el('ft8-tx-settings').open=true;
  el('ft8-tx-enable').focus();
  return;
 }
 void ft8TxAction('send');
};
el('ft8-tx-stop').onclick=()=>ft8TxAction('stop');

let mskCQSlot=null;
function mskParity(){
 const period=Number(el('msk-period').value), select=el('msk-parity'), prior=select.value||'even';
 select.replaceChildren(new Option(period===15?'00 / 30':'00','even'),new Option(period===15?'15 / 45':'30','odd'));
 const seconds=Number(mskCQSlot?.slice(6,8));
 select.value=Number.isFinite(seconds)?(Math.floor(seconds/period)%2?'even':'odd'):prior;
}
mskParity();
el('msk-period').onchange=mskParity;
el('msk-other').oninput=event=>{event.target.value=event.target.value.toUpperCase();};
async function mskAction(action, selectReply=false){
 const result=el('msk-tx-result');
 try{
  const response=await fetch('/msk-tx',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({action,other:el('msk-other').value.trim(),report:Number(el('msk-report').value),
    period:Number(el('msk-period').value),parity:el('msk-parity').value,
    text:el('msk-message').value,hz:currentState?.hz,
    fixture:action==='simulate',retry:el('msk-retry').checked,auto:el('msk-auto').checked,callFirst:el('msk-first').checked,maxAttempts:Number(el('msk-max').value),watchdog:Number(el('msk-watchdog').value),logAuto:el('msk-log-auto').checked})});
  if(action==='wav'&&response.ok){
   const url=URL.createObjectURL(await response.blob()), link=document.createElement('a');
   link.href=url;link.download='msk144-tx.wav';link.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
   return;
  }
  const data=await response.json();
  if(!response.ok)throw Error(data.error||data.message||'Operazione MSK144 non riuscita.');
  if(action==='generate'){
   const select=el('msk-message');
   select.replaceChildren(...data.messages.map(text=>new Option(text,text)));
   select.selectedIndex=selectReply&&data.messages.length>1?1:0;
  }
  result.textContent=data.message||'';
 }catch(error){result.textContent=error.message;}
}
for(const action of ['generate','wav','simulate','stop'])el('msk-'+action).onclick=()=>mskAction(action);
el('msk-arm').onclick=()=>{
 if(currentState?.mskTxArmed)mskAction('disarm');
 else if(confirm('Abilitare il TX RF MSK144? La sequenza parte solo con Avvia TX.'))mskAction('arm');
};
el('msk-send').onclick=()=>{
 if(confirm('Avviare la sequenza MSK144 sulla frequenza e sul turno selezionati?'))mskAction('send');
};
function showMskTx(s){
 const active=s.digitalMode==='MSK144';
 el('msk-tx-panel').hidden=!active;
 if(!active)return;
 const busy=!!s.mskTxBusy, armed=!!s.mskTxArmed;
 el('msk-arm').textContent=armed?'Disabilita TX RF':'Abilita TX RF';
 el('msk-send').disabled=!armed||busy||s.ft8TxBusy||s.transmitting;
 el('msk-send').style.background=busy?(s.transmitting?'#a21d35':'#184b7b'):'';
 el('msk-chat').textContent=(s.mskTxConversation||[]).map(row=>row.utc+' UTC · '+row.direction+' · '+row.message).join('\n');
 el('msk-simulate').disabled=!!s.ft8TxBusy||s.transmitting;
 el('msk-stop').disabled=!busy;
 el('msk-send').textContent=busy&&!s.mskTxSimulation?(s.transmitting?'ON AIR':'TX WAIT'):'Avvia TX';
 el('msk-tx-state').textContent=[s.mskTxSimulation?'Simulazione · RX':'',s.mskTxStatus,
  s.mskTxMessage,s.mskTxNextSlot?'Slot '+s.mskTxNextSlot+' UTC':'',
  s.mskTxAttempts?s.mskTxAttempts+'/'+(s.mskTxMaxAttempts||3)+' invii':''].filter(Boolean).join(' · ');
}
function selectMskCQ(caller,report,slot){
 el('msk-other').value=caller;
 el('msk-report').value=Math.max(-50,Math.min(49,Number(report)||0));
 mskCQSlot=slot;mskParity();
 el('msk-tx-panel').open=true;
 void mskAction('generate',true);
}
const logForm=el('ft8-log-form'), logDialog=el('ft8-log-dialog');
el('ft8-log-open').onclick=()=>{
 const values=logForm.elements;
 const other=el('ft8-othercall').value.trim().toUpperCase();
 const contact=qso?.other===other?qso:null;
 const hz=contact?.hz??currentState?.rfHz??currentState?.hz;
 values.call.value=other;
 values.start.value=contact?.start||utcForSlot(null);
 values.mhz.value=hz==null?'':(hz/1e6).toFixed(6);
 values.grid.value=contact?.grid||'';
 values.sent.value='';
 values.received.value=contact?.received||'';
 el('ft8-log-status').textContent='';
 logDialog.showModal();
};
el('ft8-log-close').onclick=()=>logDialog.close();
logForm.onsubmit=async event=>{
 event.preventDefault();
 const button=logForm.querySelector('button[type="submit"]'), status=el('ft8-log-status');
 button.disabled=true;
 try{
  const data=Object.fromEntries(new FormData(logForm));
  data.hz=Math.round(Number(data.mhz)*1e6);
  const response=await fetch('/ft8-log',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  status.textContent=(await response.json()).message;
 }catch(error){status.textContent='Salvataggio del QSO non riuscito.';}
 finally{button.disabled=false;}
};
function formatVfo(hz){
 const digits=String(Math.floor(hz/10)).padStart(6,'0');
 return digits.slice(0,-5)+'.'+digits.slice(-5,-2)+'.'+digits.slice(-2)+
        (hz%10 || el('vfo-step').value==='1' ? hz%10 : '');
}
const vfoButton=el('vfo'), vfoStep=el('vfo-step'), wheelHint=el('vfo-wheel');
function renderVfo(hz){
 if(hz==null){vfoButton.textContent='—';wheelHint.textContent='';return;}
 const [mhz,khz,units]=formatVfo(hz).split('.');
 // Keep the 1 Hz target under the pointer when the last digit rolls through zero.
 const keepHz=vfoButton.children.length===6 && vfoButton.lastElementChild.matches(':hover');
 const digits=khz+(keepHz?units.padEnd(3,'0'):units);
 // Reuse the digit elements across polling and CI-V confirmations.
 if(vfoButton.children.length!==digits.length){
  vfoButton.replaceChildren(mhz+'.');
  for(let i=0;i<digits.length;i++){
   if(i===3)vfoButton.append('.');
   const digit=document.createElement('span');
   digit.dataset.vfoStep=10**(5-i);
   vfoButton.append(digit);
  }
 }
 if(vfoButton.firstChild.data!==mhz+'.')vfoButton.firstChild.data=mhz+'.';
 for(let i=0;i<digits.length;i++){
  const digit=vfoButton.children[i];
  if(digit.textContent!==digits[i])digit.textContent=digits[i];
 }
}
const rtModal=document.createElement('dialog');
rtModal.style.cssText='max-width:760px;width:94%;background:#102030;color:#e8f4ff;border:1px solid #5b86a4;border-radius:14px;padding:20px';
rtModal.innerHTML='<header><h2>VFO A/B · Memorie · SWR</h2><button id="rt-close">Chiudi</button></header><div style="display:grid;grid-template-columns:1fr 1fr;gap:12px"><div><b>VFO selezionato / RX</b><h2 id="rt-rx">—</h2></div><div><b>VFO secondario</b><h2 id="rt-tx">—</h2></div></div><button id="rt-a">VFO A</button> <button id="rt-b">VFO B</button> <button id="rt-split">SPLIT</button><p><input id="rt-hz" type="number" step="0.000001" placeholder="MHz"><button id="rt-set">Imposta RX</button> <button id="rt-other">Imposta altro VFO</button></p><h3>Memorie radio</h3><input id="rt-channel" type="number" min="1" max="99" value="1"><input id="rt-name" maxlength="10" placeholder="Nome memoria"><button id="rt-read">Leggi</button> <button id="rt-recall">Richiama</button> <button id="rt-save">Salva VFO</button><p id="rt-memory">—</p><h3 id="rt-swr-title">SWR · SIMULAZIONE</h3><select id="rt-band"></select> <button id="rt-plot">Simula banda</button> <select id="rt-load"><option value="antenna">Antenna</option><option value="dummy">Carico 50 Ω</option></select> <button id="rt-scan">Scansione RF</button> <button id="rt-stop">Annulla RF</button><p id="rt-swr-status"></p><canvas id="rt-chart" width="640" height="180" style="width:100%;background:#091521"></canvas><p id="rt-status"></p>';
document.body.append(rtModal);
let rtState={};
async function rtAction(action,extra={}){
 try{const r=await fetch('/radio-tools',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,...extra})});const d=await r.json();if(!r.ok)throw Error(d.message||'Errore CI-V');
 if('selected'in d){rtState=d;el('rt-rx').textContent=(d.selected/1e6).toFixed(6)+' MHz · '+d.vfo;el('rt-tx').textContent=(d.other/1e6).toFixed(6)+' MHz'+(d.split?' · TX':'');el('rt-split').style.background=d.split?'#1766ad':'';el('rt-split').textContent=d.split?'SPLIT ON':'SPLIT OFF';}
 if('channel'in d)el('rt-memory').textContent=d.empty?'Canale '+d.channel+' · vuoto':d.channel+' · '+d.name+' · '+(d.hz/1e6).toFixed(6)+' MHz · '+d.mode;
 if(d.points)renderSWR(d);
 el('rt-status').textContent='OK';}catch(e){el('rt-status').textContent=e.message;}
}
let rtScanShown=false;
function renderSWR(d){
 const c=el('rt-chart').getContext('2d');c.clearRect(0,0,640,180);c.font='12px sans-serif';c.fillStyle='#b8d5e7';
 const real=!d.simulated; const low=real?(d.band==="6m"?50:7):d.points[0]?.[0],high=real?(d.band==="6m"?52:7.2):d.points.at(-1)?.[0];
 const max=Math.max(1,...d.points.map(p=>p[1])), top=real&&max<=1.4?1.5:real&&max<=2.4?2.5:4;
 const x=f=>35+(f-low)/(high-low)*590,y=v=>150-(Math.min(top,v)-1)*120/(top-1);
 for(let i=0;i<=5;i++){let v=1+i*(top-1)/5,py=y(v);c.fillStyle='#b8d5e7';c.fillText(v.toFixed(1),5,py);c.strokeStyle='#29465a';c.beginPath();c.moveTo(35,py);c.lineTo(625,py);c.stroke()}
 c.fillText(low+' MHz',35,172);c.fillText(high+' MHz',545,172);c.strokeStyle='#75dfb7';c.lineWidth=2;
 if(real){
  let prev=null;for(const p of d.points){if(prev&&p[0]-prev[0]<(high-low)/7){c.beginPath();c.moveTo(x(prev[0]),y(prev[1]));c.lineTo(x(p[0]),y(p[1]));c.stroke()}c.beginPath();c.arc(x(p[0]),y(p[1]),4,0,2*Math.PI);c.fillStyle='#75dfb7';c.fill();prev=p;}
  for(const p of d.skipped||[]){c.fillStyle='#c9a96f';c.fillRect(x(p.hz/1e6)-2,144,4,6);}
 }else{c.beginPath();d.points.forEach((p,i)=>i?c.lineTo(x(p[0]),y(p[1])):c.moveTo(x(p[0]),y(p[1])));c.stroke();}
 const range=d.points.length?' · SWR '+Math.min(...d.points.map(p=>p[1])).toFixed(2)+'–'+max.toFixed(2):'';
 el('rt-swr-title').textContent=real?'SWR · MISURA REALE '+d.band+' (indicativa)':'SWR · SIMULAZIONE';
 el('rt-swr-status').textContent=real?(d.status+' · '+d.points.length+' misure · '+(d.skipped||[]).length+' saltate'+range+(d.rx?' · RX confermato':'')+(d.quality?' · '+d.quality:'')):'';
 el('rt-scan').disabled=!!d.running;el('rt-stop').disabled=!d.running;
}

el('rt-scan').onclick=()=>{const band=el("rt-band").value;if(!["40m","6m"].includes(band)){alert("Scansione reale disponibile su 40 e 6 m");return}if(confirm("Scansione RF "+band+", tuner OFF e potenza minima. Confermi?")){rtScanShown=true;rtAction("swr-start",{band,load:el("rt-load").value,confirmed:true})}};
el('rt-stop').onclick=()=>rtAction('swr-cancel');
for(const b of ['160m','80m','60m','40m','30m','20m','17m','15m','12m','10m','8m','6m','4m'])el('rt-band').add(new Option(b,b));
el('rt-band').value='40m';
el('radio-tools-open').onclick=()=>{rtModal.showModal();rtAction('read');rtScanShown=!!currentState?.swrScan;if(rtScanShown){el("rt-band").value=currentState.swrScan.band;renderSWR(currentState.swrScan);}else rtAction('swr',{band:el('rt-band').value})};
el('rt-close').onclick=()=>rtModal.close();
el('rt-a').onclick=()=>rtAction('select',{vfo:'A'});
el('rt-b').onclick=()=>rtAction('select',{vfo:'B'});
el('rt-split').onclick=()=>rtAction('split',{on:!rtState.split});
el('rt-set').onclick=()=>rtAction('frequency',{hz:Math.round(+el('rt-hz').value*1e6),selected:true});
el('rt-other').onclick=()=>rtAction('frequency',{hz:Math.round(+el('rt-hz').value*1e6),selected:false});
el('rt-read').onclick=()=>rtAction('memory',{channel:+el('rt-channel').value});
el('rt-recall').onclick=()=>rtAction('recall',{channel:+el('rt-channel').value});
el('rt-save').onclick=()=>{if(confirm('Salvare il VFO nel canale selezionato?'))rtAction('save',{channel:+el('rt-channel').value,name:el('rt-name').value,confirmed:true})};
el('rt-plot').onclick=()=>{if(!currentState?.swrScan?.running){rtScanShown=false;rtAction('swr',{band:el('rt-band').value})}};
async function controllerPower(on){
 try {
  const r=await fetch('/controller-power',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({on})});
  const result=await r.json(); if(!r.ok) throw Error(result.message);
  applyControllerStandby(result.controllerStandby);
 }catch(e){if(on)el('controller-status').textContent=e.message;else alert(e.message);}
}
function applyControllerStandby(off){
 el('controller-standby').hidden=!off;
 document.querySelector('main').inert=!!off;
}
el('controller-off').onclick=()=>controllerPower(false);
el('controller-on').onclick=()=>controllerPower(true);
async function refresh(){
 try{
  const s=await (await fetch('/state',{cache:'no-store'})).json();
  const previousToneLimits=currentState?.ft8TxToneLimits?.join(',');
  currentState=s;
  el('updates-open').textContent=s.updateAvailable?'↑ Aggiornamento disponibile / Update available':'↑ Aggiornamenti / Updates';
  el('updates-open').style.background=s.updateAvailable?'#175739':'';
  if(s.swrScan&&(s.swrScan.running||rtScanShown)){rtScanShown=true;renderSWR(s.swrScan);}
  applyControllerStandby(s.controllerStandby);
  if(s.ft8TxToneLimits){
   [txTone.min,txTone.max]=s.ft8TxToneLimits;
   const [low,high]=s.ft8TxPassband;
   txTone.title='Banda TX USB-D letta via CI-V: '+low+'–'+high+' Hz';
  }else txTone.title='Banda TX USB-D in attesa di lettura CI-V';
  if(previousToneLimits!==s.ft8TxToneLimits?.join(','))updateTxTone();
  const cw=s.mode==='CW' || s.mode==='CWR';
  el('cw-side').textContent=s.cwSide||'—';
  el('cw-reverse').textContent=s.mode==='CWR'?'CW':'CW-R';
  el('cw-reverse').disabled=!cw||s.transmitting||s.ft8TxBusy||s.mskTxBusy;
  const rtty=s.mode==='RTTY' || s.mode==='RTTYR';
  const ft8=s.ft8 && s.mode==='PKTUSB';
  const digital=s.mode==='PKTUSB' ? s.digitalMode : null;
  const sstv=s.sstv===true;
  el('sstv-panel').hidden=!sstv;
  if(sstv){
   showEqslCalls("sstv-eqsl-calls",s.eqslSstvCalls);
   const pic=el('sstv-image');
   pic.hidden=!s.sstvLines;
   const source='/sstv.png?v='+s.sstvSeq;
   if(!pic.hidden&&pic.getAttribute('src')!==source)pic.src=source;
   const lock=el('sstv-lock');
   lock.title=s.sstvRxMode==='Auto' ? 'Riconoscimento automatico VIS o cadenza di riga' : 'Formato selezionato: '+s.sstvRxMode;
   const immediate=s.sstvImmediate&&!s.sstvFinished;
   lock.setAttribute('aria-pressed',String(!!immediate));
   el('sstv-wait').setAttribute('aria-pressed',String(!immediate));
   const rxMode=s.sstvRxMode==='Auto'?'Auto · VIS/Sync':s.sstvRxMode;
   el('sstv-status').textContent=s.sstvLines
    ? (s.sstvFinished?'Ricezione terminata':s.sstvRecovering?'Ricerca sync di riga':immediate&&!s.sstvSynced?'Decodifica senza sync':'Sincronizzato')+' · '+s.sstvMode+(s.sstvPartial?' · Parziale':'')+' · '+s.sstvLines+'/'+s.sstvTotal
    : 'Ricerca sincronismo · '+rxMode;
  }
  const maxPower=s.rfHz!=null?5:s.digitalMode==='MSK144'?25:ft8?50:100;
  rfPower.max=maxPower;
  rfPower.disabled=s.rfPower==null||s.ft8TxBusy;
  if(document.activeElement!==rfPower||rfPower.disabled){
   if(s.rfPower!=null)rfPower.value=s.rfPower;
   rfPowerValue.textContent=s.rfPower==null?'—':s.rfPower+'%';
  }
  rfPower.title=maxPower<100?'Massimo '+maxPower+'% in '+(s.rfHz!=null?'TRV':'FT8'):'Potenza RF impostata sulla radio';
  el('rx-heading').textContent=t(cw?'Spettro audio CW':rtty?'Spettro audio RTTY':'Spettro audio RX');
  el('decoder-title').textContent=digital&&digital!=='JS8'?digital+' RX':cw?'CW RX':rtty?'RTTY RX':t('Stato radio');
  document.querySelector('.live-panel').toggleAttribute('data-cw',cw);
  updateRbnLayout(cw);
  const cwPitch=s.cwPitchHz??600;
  el('cw-pitch').value=String(cwPitch);
  const afcReadout=s.cwSkimmer?(s.cwSkimmerRows||[]).map(r=>'CW'+r.channel+' '+r.hz+' Hz').join(' · '):s.cwAfcStatus||'';
  el('rbn-afc-state').textContent=s.cwAfc?'AFC ON'+(afcReadout?' · '+afcReadout:''):'AFC OFF';
  el('cw-auto').textContent=s.cwAfc?'AFC ON':'AFC OFF';
  el('cw-auto').setAttribute('aria-pressed',String(!!s.cwAfc));
  if(s.cwAfc||s.cwSkimmer)el('cw-center-status').textContent=s.cwAfc?afcReadout:'AFC OFF';
  el('cw-auto').disabled=!!(s.transmitting||s.rfHz!=null);
  el('radio-summary').hidden=!!digital&&digital!=='JS8'||cw||rtty;
  el('summary-mode').textContent=s.mode||'—';
  el('summary-filter').textContent=s.filterHz?'FIL'+(s.filter||'—')+' · '+s.filterHz+' Hz':'—';
  el('summary-power').textContent=s.rfPower==null?'—':s.rfPower+'%';
  el('summary-civ').textContent=s.baud?s.baud+' baud':'—';
  el('summary-clock').textContent=t(s.ntp?'NTP sincronizzato':'NTP in attesa');
  el('ft8-identity').hidden=!ft8;
  const locator=(s.locator||'').toUpperCase();
  el('ft8-config-open').textContent=locator?'Locator '+locator:'Locator FT8';
  if(!editingCall&&!savingCall&&document.activeElement!==myCall)myCall.value=s.callsign||'';
  el('ft8').hidden=!ft8;
  const rttyPreset=el('rtty-preset');
  rttyPreset.hidden=!rtty||!s.rttyPresetHz;
  rttyPreset.disabled=s.transmitting||s.ft8TxBusy;
  if(!rttyPreset.hidden)rttyPreset.textContent=(s.rttyPresetHz/1e6).toFixed(3)+' MHz · RTTY';
  const js8=digital==='JS8';
  el('js8-results').hidden=!js8;
  if(js8){
   el('js8-speed').value=s.js8Speed||'Normal';
   el('js8-cq').setAttribute('aria-pressed',String(!!s.js8CqOnly));
   el('js8-tx-cancel').hidden=!s.js8TxBusy;
   el('js8-tx-rf').hidden=!s.js8TxRfAvailable;
   el('js8-tx-status').textContent=s.js8TxStatus||'';
   el('js8-status').textContent=s.js8Status||'Attesa segnale JS8';
   updateJs8Chat(s);
   const tbody=el('js8-rows'), rows=(s.js8Rows||[]).filter(r=>!s.js8CqOnly||r.cq), key=JSON.stringify(rows)+JSON.stringify(s.eqslJs8Calls);
   if(tbody.dataset.rows!==key){
    tbody.dataset.rows=key;
    tbody.replaceChildren(...rows.slice().reverse().map(row=>{
     const tr=document.createElement('tr');
     for(const field of ['utc','call','db','tone','speed','message']){
      const td=document.createElement('td');
      if(field==='call' && row.call!=='—'){
       const button=document.createElement('button');button.type='button';button.textContent=row.call;
       button.title='Apri conversazione';button.onclick=()=>openJs8Chat(row.call);td.append(button);if((s.eqslJs8Calls||[]).includes(row.call.toUpperCase()))td.append(eqslBadge());
      }else td.textContent=row[field];
      tr.append(td);
     }
     return tr;
    }));
   }
  }
  const aprs=digital==='APRS';
  const rpr=digital==='RPR';
  el('rpr-results').hidden=!rpr;
  el('aprs-results').hidden=!aprs;
  if(aprs){
   el('aprs-status').textContent=s.aprsStatus||'Attesa audio · AFSK 300 baud';
   const tbody=el('aprs-rows'), rows=s.aprsRows||[], key=JSON.stringify(rows)+JSON.stringify(s.eqslAprsCalls);
   if(tbody.dataset.rows!==key){
    tbody.dataset.rows=key;
    tbody.replaceChildren(...rows.slice().reverse().map(packet=>{
     const row=document.createElement('tr');
     for(const field of ['utc','call','route','position','message']){const td=row.insertCell();td.textContent=packet[field];if(field==='call'&&(s.eqslAprsCalls||[]).includes(String(packet.call).split('-')[0].toUpperCase()))td.append(eqslBadge());}
     return row;
    }));
   }
  }
  el('ft8-results').hidden=!digital||js8||aprs||rpr;
  el('ft8-tx-panel').hidden=!ft8;
  showMskTx(s);
  showFt8Automation(s);
  el('waterfall').toggleAttribute('data-tx-tone',ft8&&(!followCQTone.checked||(s.ft8TxBusy&&!s.transmitting)));
  updateTxButtons();
  el('cw-display').hidden=!cw&&!rtty;
  cwQrzStatus(s,cw);
  el('cw-skimmer-toggle').hidden=!cw;
  const ai=el('cw-ai'), aiStatus=el('cw-ai-status');
  ai.hidden=!cw;
  ai.disabled=!s.cwAi&&s.transmitting!==false;
  ai.textContent=s.cwAi?'AI CW ON':'AI CW OFF';
  ai.setAttribute('aria-pressed',String(!!s.cwAi));
  const aiError=s.cwAiStatus==='error', it=uiLocale==='it';
  aiStatus.hidden=!cw||(!s.cwAi&&!aiError);
  aiStatus.toggleAttribute('data-error',aiError);
  const aiLanes=s.cwSkimmer?(s.cwSkimmerRows||[]).filter(r=>r.cwAiActive).map(r=>'CW'+r.channel):s.cwAiActive?['RX']:[];
  const aiInfo=aiError?(it?'CW standard · premi AI CW per riprovare':'Standard CW · press AI CW to retry'):
   s.cwAiStatus==='preparing'?(it?'Preparazione AI · CW standard attivo':'Preparing AI · standard CW active'):
   s.cwAiStatus==='paused'?(it?'In pausa':'Paused'):aiLanes.length?aiLanes.join(' + '):(it?'In ascolto…':'Listening…');
  const aiLine='DeepCW Narrow · '+aiInfo;
  if(aiStatus.textContent!==aiLine)aiStatus.textContent=aiLine;
  el('cw-clear').hidden=!cw;
  el('cw-clear').disabled=s.transmitting!==false;
  el('cw-skimmer-toggle').setAttribute('aria-pressed',String(!!s.cwSkimmer));
  el('cw-skimmer').hidden=!cw||!s.cwSkimmer;
  const standardHint=el('cw-standard-hint');
  standardHint.hidden=cw&&!!s.cwSkimmer;
  const hint=t(s.cwAfc?'Seleziona il picco da seguire senza spostare il VFO.':'Clicca sul picco per portarlo sulla linea gialla.');
  if(standardHint.textContent!==hint)standardHint.textContent=hint;
  el('cw-skimmer-controls').hidden=!cw||!s.cwSkimmer;
  updateSkimmerControls(s);
  el('cw-skimmer-markers').hidden=!cw||!s.cwSkimmer;
  el('cw-transcript').hidden=cw&&!!s.cwSkimmer;
  if(cw&&s.cwSkimmer){
   const channels=s.cwSkimmerRows||[];
   const markerColors=['#4cf19a','#69baff','#f8ca64','#f58fd4'];
   el('cw-skimmer-markers').replaceChildren(...channels.map((channel,index)=>{
    const marker=document.createElement('span');marker.className='cw-skimmer-marker';marker.style.color=markerColors[(channel.channel??index+1)-1];
    marker.style.setProperty('--tone-position',(100*channel.hz/audioWidth)+'%');
    const label=document.createElement('span');label.textContent='CW'+(channel.channel??index+1);marker.append(label);return marker;
   }));
   const streams=el('cw-skimmer-rows');
    const logs=channels.concat(s.cwSkimmerHeld||[]).sort((a,b)=>a.channel-b.channel);
    while(streams.children.length>logs.length)streams.lastElementChild.remove();
    logs.forEach((channel,index)=>{
    const number=channel.channel??index+1;
    let panel=streams.children[index];
    if(!panel){
     panel=document.createElement('div');
     panel.className='cw-channel';
     panel.innerHTML='<header><b></b><span></span></header><div class="cw-contacts"></div><div class="cw-channel-text" role="log" tabindex="0"></div>';
     streams.append(panel);
    }
    const [head,ids,log]=panel.children;
    const [name,info]=head.children;
    name.textContent='CW'+number;
    name.style.color=markerColors[number-1];
     info.textContent=channel.held?'RX · '+t('Storico locale'):channel.hz+' Hz · '+(channel.wpm??'—')+' WPM';
    showCwQrzCalls(ids,channel.contacts);
    log.setAttribute('aria-label',name.textContent);
    const message=channel.transcript||channel.text||'…';
    if(log.textContent!==message){
     const follow=log.scrollHeight-log.scrollTop-log.clientHeight<5;
     log.textContent=message;
     if(follow)log.scrollTop=log.scrollHeight;
    }
   });
   el('cw-skimmer-status').textContent=channels.length+((s.cwSkimmerTones||[]).some(Boolean)?'/2 · Manual':'/4 · Auto')+' · '+(s.transmitting?'TX — paused':'RX');
  }
  if(cw||rtty){
   if(cw)showCwQrzCalls(el('cw-eqsl-calls'),s.cwSkimmer?null:s.cwContacts);
   else showEqslCalls("cw-eqsl-calls",s.eqslTextCalls);
   el('cw-speed').textContent=rtty?(s.rttyBaud==null?t('Auto baud · ricerca'):s.rttyBaud+' baud · '+s.rttyShift+' Hz'):(s.cwWpm??'—')+' WPM';
   const upperTone=2125+(s.rttyShift||170);
   const reverseTones=(s.mode==='RTTYR')!==(s.rttyShift===450);
   el('decoder-tones').textContent=rtty?(reverseTones?'M '+upperTone+' / S 2125 Hz':'M 2125 / S '+upperTone+' Hz'):cwPitch+' Hz';
   const decoded=rtty?s.rttyText:s.cwText;
   const transcript=el('cw-transcript'), message=decoded||t(rtty?'In attesa di un segnale RTTY':'In attesa di un segnale CW');
   transcript.toggleAttribute('data-waiting',!decoded);
   if(transcript.textContent!==message){
    const atEnd=transcript.scrollHeight-transcript.scrollTop-transcript.clientHeight<=4;
    transcript.textContent=message;
    if(atEnd)transcript.scrollTop=transcript.scrollHeight;
   }
  }
  el('cw-center').hidden=!cw;
  el('cw-center').style.display=cw?'flex':'none';
  el('spectrum').toggleAttribute('data-cw',cw);
  const reversed=(s.mode==='RTTYR')!==(s.rttyShift===450);
  const canCenterRtty=rtty&&s.rfHz==null;
  el('rtty-center').hidden=!rtty;
  el('spectrum').parentElement.toggleAttribute('data-rtty-center',canCenterRtty);
  if(!canCenterRtty)el('rtty-center-status').textContent='';
  const afcOffset=s.rttyAfc?(s.rttyOffsetHz||0):0;
  el('rtty-profile').value=s.rttyProfile||'AUTO';
  el('rtty-afc').setAttribute('aria-pressed',String(!!s.rttyAfc));
  el('rtty-afc-offset').textContent=s.rttyAfc?(afcOffset>0?'+':'')+afcOffset+' Hz':'';
  const highTone=2125+(s.rttyShift||170);
  for(const [id,hz] of [['rtty-mark',reversed?highTone:2125],['rtty-space',reversed?2125:highTone]]){
   const marker=el(id);
   if(rtty)marker.style.setProperty('--tone-position',(100*(hz+afcOffset)/audioWidth)+'%');
   marker.hidden=!rtty||hz+afcOffset>audioWidth;
  }
  renderVfo(s.hz==null?null:s.rfHz??s.hz);
  if(!canStep()){pendingSteps.length=0;wheelHint.textContent='';}
  else if(!wheelHint.textContent && vfoButton.matches(':hover'))showWheelStep(vfoButton.querySelector(':hover')||vfoButton);
  el('vfo').title=s.hz==null?'':s.hz+' Hz';
  el('vfo').toggleAttribute('data-tx',s.transmitting===true);
  el('vfo').setAttribute('aria-label',s.transmitting?'VFO in trasmissione':'Apri selettore bande');
  el('data-mod-open').textContent=s.dataMod?'DATA MOD · '+s.dataMod:'DATA MOD';
  el('data-mod-open').disabled=!s.dataMod||s.transmitting||s.ft8TxBusy;
  if(s.antennaResult && s.antennaResult!==lastAntennaResult){
   lastAntennaResult=s.antennaResult;el('antenna-result').textContent=s.antennaResult;
  }
  el('antenna-tuner').hidden=s.antennaOn!==true;
  if(!el('antenna-tune').disabled){
   el('antenna-tune').textContent=s.antennaOn===false?'Inserisci e accorda':'Avvia accordatura';
  }
  el('antenna-baseline').hidden=s.antennaOn!==false;
  el('antenna-measure-live').textContent=s.antennaMeasuring
   ? (s.antennaBaseline?.value?'SWR CI-V '+s.antennaBaseline.value+' · '+s.antennaBaseline.raw:'Portante di misura RTTY…')
   : '';

  el('antenna-compare').hidden=s.antennaOn!==false;
  el('antenna-compare').disabled=Boolean(s.antennaMeasuring||s.antennaComparing);
  el('antenna-compare').textContent=s.antennaComparing?'Confronto in ascolto…':'Confronta con radio';
  el('antenna-baseline').disabled=Boolean(s.antennaMeasuring||s.antennaComparing);
  el('antenna-baseline').textContent=s.antennaMeasuring?'Misura in corso…':'Misura Prima';
  const swr=s.antennaSwr;
  const sameDial=swr && swr.hz===s.hz && !s.rfHz;
  el('antenna-menu-open').dataset.state=sameDial && swr.high?'high':
    s.antennaOn===true?(sameDial?'good':'on'):'off';
  const baseline=s.antennaBaseline?.hz===s.hz?s.antennaBaseline.value:null;
  el('antenna-swr').textContent=swr || baseline
   ? 'SWR · Prima '+(baseline||(sameDial?swr.before:null)||'—')+
     ' · Dopo '+(sameDial?swr.last:'—')
   : 'SWR —';
  el('vfo-rxtx').textContent=s.transmitting?'TX':'RX';
  el('vfo-rxtx').toggleAttribute('data-tx',Boolean(s.transmitting));
  el('vfo-detail').textContent=s.rfHz==null?'VFO A · MHz':'RF · IF '+(s.hz/1e6).toFixed(6)+' MHz';
  const strength=s.strength;
  const meterPercent=strength==null?0:Math.max(0,Math.min(100,(strength+54)/114*100));
  el('meter-level').style.width=meterPercent+'%';
  el('meter-level').style.setProperty('--meter-scale',meterPercent>0?10000/meterPercent+'%':'100%');
  el('meter-text').textContent=strength==null?'—':strength>0?'S9 +'+strength+' dB':'S'+Math.max(0,Math.round(9+strength/6));
  for(const button of document.querySelectorAll('[data-rx]')){
   const control=button.dataset.rx, value=s.rx?.[control];
   button.disabled=value==null;
   button.setAttribute('aria-pressed',String(Boolean(value)));
   if(control==='PREAMP')button.textContent=value?'PRE '+value:'PRE';
  }
  const marineMode=s.marineRx?.mode;
  el('mode').textContent=marineMode||(sstv?'SSTV':digital||(s.mode==='PKTUSB'?'USB-D':s.mode==='RTTYR'?'RTTY-R':s.mode||'—'));
  el('mode').classList.toggle('marine-active',!!marineMode);
  for(const button of el('modes').querySelectorAll('[data-marine]'))button.setAttribute('aria-pressed',String(button.dataset.marine===marineMode));
  el('filter').textContent=s.filter?'FIL'+s.filter+(s.filterHz==null?'':' · '+s.filterHz+' Hz'):s.filterHz==null?'—':s.filterHz+' Hz';
  const iso=s.utc||'';
  el('utc').textContent=iso?iso.slice(0,10).split('-').reverse().join('/')+' · '+iso.slice(11,19)+' UTC':'— UTC';
  el('ntp-status').textContent=s.ntp?t('Controller sincronizzato')+' · '+s.ntpServer:t('Attesa sincronizzazione NTP');
  if(!digital)el('ft8-progress-panel').hidden=true;
  const systemTime=Date.parse(iso);
  el('ft8-system-clock').textContent=Number.isFinite(systemTime)
   ? 'Sistema '+new Date(systemTime).toISOString().slice(11,19)+' UTC · '+(s.ntp?'NTP OK':'NTP in attesa')
   : 'Sistema — UTC';
  el('ft8-decoding').textContent=s.decoding?'Decodifica '+s.decoding+' UTC':'';
  el('radio').textContent=s.radio;
  el('ft8-display').textContent=digital?digital+' RX · radio in USB-D':'';
  advanceQSO(s);
  showFt8Chat(s);
  void maybeAutoLog(s);
  renderMessages(s);
 }catch(e){el('radio').textContent='Server non raggiungibile';}
}
function directedFt8(text,own){
 const [to,from,tail,...extra]=text.trim().split(/\s+/).map(word=>word.replace(/^<([^<>]+)>$/,'$1').toUpperCase());
 if(!own||to!==own||from===own)return null;
 const transition=!extra.length&&txCallPattern.test(from)?
  qsoResponse('waitLocator',tail)||qsoResponse('waitReport',tail)||qsoResponse('waitFinal',tail):null;
 return {text,from,tail,transition};
}
function renderMessages(s){
  const wspr=s.digitalMode==='WSPR', filterCQ=cqOnly&&!wspr;
  el('wspr-profile-control').hidden=!wspr;
  el('wspr-profile').value=s.wsprProfile??'Fast';
  el('cq-only').hidden=wspr;
  el('globe-open').hidden=!s.ft8;
  el('rx-mini-log').hidden=!s.ft8;
  el('decoded-frequency').textContent=wspr?'RF MHz':'Hz';
  el('decoded-message').textContent=t(wspr?'Beacon · Locator · Potenza':'Messaggio');
  const own=s.ft8?(s.callsign||'').trim().toUpperCase():'';
  const rows=filterCQ?s.messages.filter(row=>isCQ(row)||directedFt8(row[3],own)):s.messages;
  const key=s.digitalMode==='FT8'?(s.rfHz??s.hz):null;
  if(key!==ft8RxHistoryKey){ft8RxHistory=[];ft8RxHistoryKey=key;}
  if(key!==null&&s.slot){
   ft8RxHistory=[{slot:s.slot,records:s.messages,ag:s.ft8AG||[]},...ft8RxHistory.filter(item=>item.slot!==s.slot)].slice(0,8);
  }
  const visibleRows=rows.map(record=>({record,slot:s.slot,historical:false,ag:s.ft8AG||[]}));
  if(key!==null)for(const item of ft8RxHistory){
   if(item.slot===s.slot)continue;
   for(const record of item.records){
    if(!filterCQ||isCQ(record)||directedFt8(record[3],own))visibleRows.push({record,slot:item.slot,historical:true,ag:item.ag});
   }
  }
  const count=filterCQ?rows.filter(isCQ).length+' CQ su '+s.messages.length+' messaggi':s.messages.length+' '+t(wspr?'beacon ricevuti':'messaggi');
  el('rx').textContent=s.digitalMode==='MSK144'
   ? (s.slot?s.slot+' UTC · '+count:'MSK144 · ascolto pings')+(s.mskStatus?' · '+s.mskStatus:'')
   : s.slot?s.slot+' UTC · '+count+' · '+s.seconds.toFixed(2)+' s · '+s.missed+' slot persi':t('Attesa slot UTC');
  if(s.slot && s.audio)el('rx').textContent+=' · '+s.audio;
  workedLink(el('ft8-worked-warning'),el('ft8-othercall').value.trim().toUpperCase(),s);
  const revision=JSON.stringify(visibleRows.map(item=>[item.slot,item.record.slice(0,4),item.ag]))+' '+key+' '+JSON.stringify(s.ft8AG)+JSON.stringify(s.ft8WorkedToday)+' '+s.digitalMode+' '+s.slot+' '+s.locator+' '+cqOnly+' '+own+' '+JSON.stringify(s.messages.map(row=>row.slice(0,4)));
  if(shown===revision){const count=el('rows').querySelectorAll('.ft8-historical').length;if(count)el('rx').textContent+=' · '+count+' precedenti';return;}
  globeSelection=null;
  void updateGlobe();
  shown=revision;el('rows').replaceChildren();
  const scroll=el('rows').closest('.scroll');
  const maxHeight=parseFloat(getComputedStyle(scroll).maxHeight)||430;
  let previousCount=0;
  for(const {record,slot,historical,ag} of visibleRows){
   const row=el('rows').insertRow();
   if(isCQ(record))row.className='cq';
   if(historical){row.classList.add('ft8-historical');row.title='Slot precedente · '+slot+' UTC';}
   for(const value of [slot,...record.slice(0,3)])row.insertCell().textContent=value;
   const messageCell=row.insertCell(), caller=isCQ(record)?cqCaller(record[3]):'';
   if(caller && s.digitalMode==='MSK144'){
    const pick=document.createElement('button');
    pick.type='button';pick.textContent=record[3];
    pick.onclick=()=>selectMskCQ(caller,record[0],s.slot);
    messageCell.append(pick);
   }else if(s.ft8&&!historical&&(caller||directedFt8(record[3],own)?.transition)){
    const directed=directedFt8(record[3],own);
    const pick=document.createElement('button');
    pick.type='button';pick.className='cq-pick';pick.textContent=record[3];
    pick.title=directed?'Rispondi a '+directed.from+' · prenota se TX RF e TX sequenza auto sono attivi':'Prepara risposta per '+caller;
    pick.onclick=()=>prepareCQ(directed?.from||caller,s.slot,record[2],record[0],decodedGrid(record[3].trim().split(/\s+/).at(-1)),directed);
    messageCell.append(pick);
   }else messageCell.textContent=record[3];
   if((wspr||['FT4','MSK144'].includes(s.digitalMode))&&(s.ft8AG||[]).includes((wspr?record[3].trim().split(/\s+/)[0]:(caller||record[3].trim().split(/\s+/)[1]||'')).replace(/^<([^<>]+)>$/,'$1').toUpperCase())){
    const ag=document.createElement('span');ag.textContent='eQSL';ag.title='eQSL Authenticity Guaranteed';ag.className='eqsl-badge';messageCell.append(ag);
   }
   if(s.ft8){
    const from=caller||(record[3].trim().split(/\s+/)[1]||'').replace(/^<([^<>]+)>$/,'$1');
    if(ag.includes(from)){messageCell.append(eqslBadge());}
    const badge=document.createElement('a');
    badge.className='worked-today';
    if(workedLink(badge,from,s)){
     const message=messageCell.querySelector('button')||messageCell;
     message.replaceChildren(...record[3].split(/(\s+)/).map(token=>{
      if(token.replace(/^<([^<>]+)>$/,'$1').toUpperCase()!==from)return token;
      const name=document.createElement('span');
      name.className='ft8-worked-call';
      name.textContent=token;
      return name;
     }));
     messageCell.append(badge);
    }
   }
   if(directedFt8(record[3],own)){
    row.classList.add('ft8-directed');
    const badge=document.createElement('span');
    badge.className='ft8-directed-label';badge.textContent=' · A te';
    messageCell.append(badge);
   }
   const [country,code,flag,distance]=record.slice(4);
   const cell=row.insertCell();cell.className='country';
   if(flag){
    const icon=document.createElement('img');icon.src='data:image/png;base64,'+flag;icon.alt='';cell.append(icon);
   }
   cell.append(document.createTextNode((code?.length===2?countryNames.of(code.toUpperCase()):null)||country||'—'));
   row.insertCell().textContent=distance==null?'—':distance.toLocaleString('it-IT');
   if(historical){
    if(scroll.scrollHeight>maxHeight+1){row.remove();break;}
    previousCount++;
   }
  }
  if(previousCount)el('rx').textContent+=' · '+previousCount+' precedenti';
}
async function radioCommand(path,data){
 if(radioBusy)return;
 radioBusy=true;
 try{
  const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result=await response.json();
  // The shared skimmer state drives the tone label, including changes made on the touch panel.
  el('feedback').textContent=['/cw-skimmer-tone','/cw-afc-tone'].includes(path)&&response.ok?'':result.message;
  if(response.ok && result.hz!=null){
   currentState={...currentState,hz:result.hz,rfHz:result.rfHz};
   renderVfo(result.rfHz??result.hz);
   el('vfo').title=result.hz+' Hz';
  }
  if(path!=='/step')await refresh();
  else if(!response.ok)pendingSteps.length=0;
  return response.ok;
 }catch(e){pendingSteps.length=0;el('feedback').textContent='Comando non completato';return false;}
 finally{radioBusy=false;sendSteps();}
}
const tune=(hz,usb,trv=null)=>radioCommand('/tune',{hz,usb,trv});
el('locator-value').oninput=event=>{
 const input=event.target, value=input.value.toUpperCase();
 if(input.value!==value)input.value=value;
};
el('ft8-config-open').onclick=()=>{
 el('locator-value').value=(currentState?.locator||'').toUpperCase();
 el('locator-result').textContent='';
 el('ft8-config').showModal();
};
el('locator-close').onclick=()=>el('ft8-config').close();
el('locator-form').addEventListener('submit',async event=>{
 event.preventDefault();
 if(radioBusy)return;
 await radioCommand('/locator',{locator:el('locator-value').value.trim().toUpperCase()});
 el('locator-result').textContent=el('feedback').textContent;
});
el('utc').tabIndex=0;
el('utc').setAttribute('role','button');
el('utc').setAttribute('aria-label','Impostazioni orologio');
el('utc').onclick=()=>el('clock-settings').showModal();
el('utc').onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();el('utc').click();}};
el('clock-close').onclick=()=>el('clock-settings').close();
el('clock-sync').onclick=async()=>{
 if(radioBusy)return;
 el('clock-result').textContent='Sincronizzazione in corso…';
 await radioCommand('/clock',{});
 el('clock-result').textContent=el('feedback').textContent;
};
el('civ-open').onclick=()=>{
 el('civ-baud').value=currentState?.baud??19200;
 el('civ-result').textContent='';
 el('civ-settings').showModal();
};
el('data-mod-open').onclick=()=>{
 const current=currentState?.dataMod;
 el('data-mod-current').textContent=current?'Sorgente attuale: '+current:'Lettura CI-V in attesa.';
 el('data-mod-select').value=current==='MIC/ACC'?'2':current==='USB'?'3':'';
 el('data-mod-result').textContent='';
 el('data-mod-dialog').showModal();
};
el('data-mod-close').onclick=()=>el('data-mod-dialog').close();
el('data-mod-form').onsubmit=async event=>{
 event.preventDefault();
 const submit=event.currentTarget.querySelector('button:not([type])');
 submit.disabled=true;
 try{
  const response=await fetch('/data-mod',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({source:Number(el('data-mod-select').value)})});
  const result=await response.json();
  el('data-mod-result').textContent=result.message;
  if(response.ok){
   el('data-mod-current').textContent='Sorgente attuale: '+result.source;
   await refresh();
  }
 }catch(error){el('data-mod-result').textContent='DATA MOD non confermato.';}
 finally{submit.disabled=false;}
};
el('civ-close').onclick=()=>el('civ-settings').close();
el('civ-form').addEventListener('submit',async event=>{
 event.preventDefault();
 if(radioBusy)return;
 el('civ-result').textContent='Lettura del VFO in corso…';
 await radioCommand('/civ',{baud:Number(el('civ-baud').value)});
 el('civ-result').textContent=el('feedback').textContent;
});
function canStep(){
 const s=currentState;
 return s?.hz!=null && s.transmitting===false && !s.controllerStandby && !s.swrScan?.running
        && !s.ft8TxBusy && !s.mskTxBusy && !s.js8TxBusy && !s.antennaMeasuring && !s.antennaComparing;
}
function sendSteps(){
 if(radioBusy||!pendingSteps.length)return;
 if(!canStep()){pendingSteps.length=0;return;}
 void radioCommand('/step',pendingSteps.shift());
}
function step(direction,size=Number(vfoStep.value)){
 if(!canStep())return;
 // Merge adjacent notches without losing steps when the pointer changes digit.
 const last=pendingSteps.at(-1);
 if(last?.size===size && last.count*direction<0){
  last.count+=direction;
  if(!last.count)pendingSteps.pop();
 }else if(pendingSteps.reduce((n,item)=>n+Math.abs(item.count),0)<20){
  if(last?.size===size)last.count+=direction;
  else pendingSteps.push({size,count:direction});
 }
 sendSteps();
}
el('vfo-up').onclick=()=>step(1);
el('vfo-down').onclick=()=>step(-1);
vfoStep.onchange=()=>renderVfo(currentState?.rfHz??currentState?.hz);
// MHz and separators keep the selected step. Only the six fractional places
// correspond to the existing step sizes supported by the radio endpoint.
function wheelStep(target){return Number(target.dataset.vfoStep||vfoStep.value);}
function showWheelStep(target){
 const size=wheelStep(target);
 wheelHint.textContent='±'+(size>=1000?size/1000+' kHz':size+' Hz');
}
vfoButton.addEventListener('pointerover',event=>{
 if(event.pointerType!=='touch'&&canStep())showWheelStep(event.target);
});
vfoButton.addEventListener('pointerleave',()=>{wheelHint.textContent='';});
vfoButton.addEventListener('wheel',event=>{
 if(event.ctrlKey||event.metaKey||!event.deltaY)return;
 event.preventDefault();
 step(event.deltaY<0?1:-1,wheelStep(event.target));
},{passive:false});
for(const button of document.querySelectorAll('[data-rx]')){
 button.onclick=()=>radioCommand('/rx',{control:button.dataset.rx});
}
el('mode').onclick=()=>el('modes').showModal();
// Open the requested decoder locally. Only Start RX may change the VFO.
for(const button of el('modes').querySelectorAll('[data-marine]')){
 button.onclick=()=>{el('modes').close();location.assign('/marine#'+button.dataset.marine)};
}
el('filter').onclick=()=>el('filters').showModal();
for(const button of el('filters').querySelectorAll('[data-filter]')){
 button.onclick=()=>{el('filters').close();radioCommand('/filter',{filter:Number(button.dataset.filter)});};
}
function changeMode(mode){el('modes').close();radioCommand('/mode',{mode});}
for(const button of el('modes').querySelectorAll('[data-mode]'))button.onclick=()=>changeMode(button.dataset.mode);
el('tune').addEventListener('submit',e=>{e.preventDefault();tune(Math.round(Number(el('mhz').value)*1e6),false);});
el('ft8').onclick=()=>tune(14074000,true);
el('rtty-preset').onclick=()=>{
 const s=currentState;
 if(s?.rttyPresetHz && (s.mode==='RTTY'||s.mode==='RTTYR'))
  void radioCommand('/tune',{hz:s.rttyPresetHz,digital:s.mode});
};
el('rtty-afc').onclick=()=>radioCommand('/rtty-afc',{enabled:!currentState?.rttyAfc});
el('sstv-wait').onclick=()=>radioCommand('/sstv-sync',{mode:el('sstv-rx-mode').value});
el('sstv-lock').onclick=()=>{
 const mode=el('sstv-rx-mode');
 radioCommand('/sstv-sync',{mode:mode.value,immediate:true});
};
let js8ChatPeer='', js8ChatKey='', js8PeersKey='', js8ChatPending=false;
const js8Drafts=new Map();
function updateJs8Chat(s){
 const rows=s.js8Chat||[];
 const peers=[...new Set(rows.filter(r=>r.direction==='RX'||r.call==='@APRSIS').map(r=>r.call).reverse())];
 const peerKey=JSON.stringify(peers);
 if(peerKey!==js8PeersKey){
  js8PeersKey=peerKey;
  el('js8-chat-peers').replaceChildren(new Option('Scegli un nominativo',''),...peers.map(p=>new Option(p,p)));
 }
 if(!el('js8-chat').open)return;
 const history=rows.filter(r=>r.call===js8ChatPeer);
 const key=JSON.stringify([js8ChatPeer,history]);
 if(key===js8ChatKey)return;
 js8ChatKey=key;
 const list=el('js8-chat-history');
 list.replaceChildren(...history.map(row=>{
  const item=document.createElement('li');item.dataset.direction=row.direction;
  const meta=document.createElement('small');
  meta.textContent=row.direction==='RX'
   ? `${row.date} · ${row.utc} UTC · RX · ${row.speed} · ${row.db} dB · ${row.tone} Hz`
   : `${row.date} · ${row.utc} UTC · ${row.direction==='TX'?'TX':'Simulata'}`;
  item.append(meta,document.createTextNode(row.message));
  return item;
 }));
 list.scrollTop=list.scrollHeight;
}
function openJs8Chat(call){
 js8ChatPeer=call;js8ChatKey='';
 clearJs8Review();
 el('js8-chat-title').textContent='Chat JS8Call · '+call;
 el('js8-chat-text').value=js8Drafts.get(call)||'';
 el('js8-chat-status').textContent='';
 el('js8-chat').showModal();updateJs8Chat(currentState||{});
 el('js8-chat-text').focus();
}
el('js8-chat-peers').onchange=event=>{
 const call=event.target.value;event.target.value='';if(call)openJs8Chat(call);
};
el('js8-gateway').onchange=async event=>{
 const template=event.target.value;event.target.value='';if(!template)return;
 try{
  const response=await fetch('/js8-chat',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({template})});
  const result=await response.json();
  if(!response.ok)throw Error(result.message);
  js8Drafts.set(result.call,result.text);openJs8Chat(result.call);
 }catch(error){el('js8-status').textContent='Modello gateway non disponibile';}
};
el('js8-chat-text').oninput=event=>{js8Drafts.set(js8ChatPeer,event.target.value);clearJs8Review();};
el('js8-chat-close').onclick=()=>el('js8-chat').close();
el('js8-chat-form').onsubmit=async event=>{
 event.preventDefault();
 if(js8ChatPending)return;
 const call=js8ChatPeer, text=el('js8-chat-text').value;
 const status=el('js8-chat-status');
 js8ChatPending=true;el('js8-chat-send').disabled=true;
 try{
  const response=await fetch('/js8-chat',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({call,text})});
  const result=await response.json();
  if(!response.ok){if(js8ChatPeer===call)status.textContent=result.message||'Simulazione non completata';return;}
  if(js8Drafts.get(call)===text)js8Drafts.delete(call);
  if(js8ChatPeer===call&&el('js8-chat-text').value===text)el('js8-chat-text').value='';
  if(js8ChatPeer===call)status.textContent=result.message;
  await refresh();
 }catch(error){if(js8ChatPeer===call)status.textContent='Simulazione non completata';}
 finally{js8ChatPending=false;el('js8-chat-send').disabled=false;}
};
let js8TxPlan=null, js8TxRequest=false;
function clearJs8Review(){
 js8TxPlan=null;
 el('js8-tx-review').hidden=true;
}
async function requestJs8Tx(data){
 if(js8TxRequest)return null;
 js8TxRequest=true;
 try{
  const response=await fetch('/js8-tx',{method:'POST',
   headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result=await response.json();
  if(!response.ok)throw Error(result.message||'Operazione non riuscita');
  return result;
 }catch(error){el('js8-chat-status').textContent=error.message;return null;}
 finally{js8TxRequest=false;}
}
el('js8-tx-prepare').onclick=async()=>{
 const call=js8ChatPeer,text=el('js8-chat-text').value;
 const result=await requestJs8Tx({action:'prepare',call,text});
 if(!result||call!==js8ChatPeer||text!==el('js8-chat-text').value||!el('js8-chat').open)return;
 js8TxPlan=result;
 el('js8-tx-preview').textContent=`${result.message} · ${(result.hz/1e6).toFixed(3)} MHz · ${result.speed} · ${result.frames} trame · ${result.tone} Hz`;
 el('js8-chat-status').textContent='';
 el('js8-tx-review').hidden=false;
};
async function confirmJs8Tx(simulation){
 if(!js8TxPlan)return;
 const result=await requestJs8Tx({action:'confirm',token:js8TxPlan.token,simulation,load:!simulation});
 if(result){clearJs8Review();el('js8-chat-status').textContent=result.message;await refresh();}
}
el('js8-tx-sim').onclick=()=>confirmJs8Tx(true);
el('js8-tx-rf').onclick=()=>confirmJs8Tx(false);
el('js8-tx-back').onclick=clearJs8Review;
el('js8-tx-cancel').onclick=async()=>{
 const result=await requestJs8Tx({action:'cancel'});
 if(result){clearJs8Review();el('js8-chat-status').textContent=result.message;await refresh();}
};
el('js8-cq').onclick=()=>radioCommand('/js8-cq',{enabled:!currentState?.js8CqOnly});
el('js8-speed').onchange=event=>radioCommand('/js8-speed',{speed:event.target.value});
el('wspr-profile').onchange=event=>radioCommand('/wspr-profile',{profile:event.target.value});
el('rtty-profile').onchange=event=>radioCommand('/rtty-profile',{profile:event.target.value});
// Conventional FT8 dial frequencies in MHz from WSJT-X Working Frequencies.
const bands=[[1.8,1.9,1.840],[3.5,3.55,3.573],['5.3',5.354,5.357],[7,7.074,7.074],
             [10,10.136,10.136],[14,14.074,14.074],[18,18.1,18.100],[21,21.074,21.074],
             [24,24.915,24.915],[28,28.074,28.074],[40,40,40.680],[50,50,50.313],[70,70,70.154],
             ['GENE',null],['TRV',null],['F-INP',null]];
const frequencyInput=el('frequency-mhz');
for(const key of ['1','2','3','4','5','6','7','8','9','.', '0','⌫']){
 const button=document.createElement('button');
 button.type='button';button.textContent=key;
 if(key==='⌫')button.setAttribute('aria-label','Cancella ultima cifra');
 button.onclick=()=>{
  if(key==='⌫')frequencyInput.value=frequencyInput.value.slice(0,-1);
  else if(key!=='.'||!/[.,]/.test(frequencyInput.value))frequencyInput.value+=key;
 };
 el('frequency-keys').append(button);
}
el('frequency-clear').onclick=()=>{frequencyInput.value='';};
el('frequency-cancel').onclick=()=>el('frequency-entry').close();
el('frequency-keypad').addEventListener('submit',async event=>{
 event.preventDefault();
 if(radioBusy)return;
 const value=frequencyInput.value.trim().replace(',','.');
 const hz=Math.round(Number(value)*1e6);
 if(!/^\d{1,2}(?:\.\d{1,6})?$/.test(value)||hz<30000||hz>74800000){
  el('frequency-error').textContent='Inserisci una frequenza da 0,030 a 74,800 MHz.';
  return;
 }
 if(await tune(hz,false))el('frequency-entry').close();
 else el('frequency-error').textContent=el('feedback').textContent;
});
function showBands(trv){
 const radioMode=currentState?.mode;
 const mode=trv?null:currentState?.sstv?'SSTV':currentState?.digitalMode;
 const ft8=mode==='FT8', ft4=mode==='FT4', wspr=mode==='WSPR';
 const sstv=mode==='SSTV', msk=mode==='MSK144', js8=mode==='JS8', packet=mode==='APRS'||mode==='RPR';
 const rtty=!trv && (radioMode==='RTTY'||radioMode==='RTTYR');
 el('band-title').textContent=t(trv?'Profili TRV · IF 28 MHz':rtty?'Selezione banda RTTY':mode?'Selezione banda '+mode:'Selezione banda');
 const buttons=el('band-buttons');
 buttons.replaceChildren();
 const options=trv?[144,432,1296,2320,5760,10368,24048].map(n=>[n,n]):
               rtty?[...__RTTY_PRESETS__,...bands.slice(-3)]:
               sstv?[...__SSTV_PRESETS__,...bands.slice(-3)]:
               packet?[...__PACKET_PRESETS__[mode],...bands.slice(-3)]:
               js8?[...__JS8_PRESETS__,...bands.slice(-3)]:
               msk?[...__MSK144_PRESETS__,...bands.slice(-3)]:
               wspr?[...__WSPR_PRESETS__,...bands.slice(-3)]:
               ft4?[...__FT4_PRESETS__,...bands.filter(([label])=>['GENE','TRV','F-INP'].includes(label))]:
               bands;
 for(const [label,mhz,ft8Mhz] of options){
  const button=document.createElement('button');button.type='button';button.textContent=label;
  const frequency=ft8 && ft8Mhz!=null?ft8Mhz:mhz;
  if((ft8 || ft4 || wspr || rtty || sstv || msk || js8 || packet) && ft8Mhz!=null){
   const detail=document.createElement('small');detail.textContent=ft8?ft8Mhz.toFixed(3):ft8Mhz;button.append(detail);
  }
  button.onclick=()=>{
   if(label==='TRV'){showBands(true);return;}
   el('bands').close();
   if(label==='F-INP'){
    frequencyInput.value='';el('frequency-error').textContent='';
    el('frequency-entry').showModal();frequencyInput.focus();return;
   }
   if(frequency===null){el('mhz').focus();return;}
   if((ft4||wspr||sstv||msk||js8||packet) && frequency!==null){radioCommand('/tune',{hz:frequency,digital:mode});return;}
   if(rtty && frequency!==null){radioCommand('/tune',{hz:frequency,digital:radioMode});return;}
   tune(trv?28000000:Math.round(frequency*1e6),ft8 && ft8Mhz!=null,trv?mhz:null);
  };
  buttons.append(button);
 }
 el('band-back').textContent=trv?'Indietro':'Chiudi';
 el('band-back').onclick=()=>trv?showBands(false):el('bands').close();
}
el('vfo').onclick=()=>{showBands(false);el('bands').showModal();};
el('band-open').onclick=el('vfo').onclick;
async function follow(){await refresh();setTimeout(follow,1000);}
follow();
const fftSize=2048, rate=12000;
const liveButton=el('audio-live'), liveStatus=el('audio-live-status');
const liveLead=.50, liveBlock=rate*2/25, liveMaxQueue=1.4;
let liveSession=null;
function scheduleLiveAudio(session,value){
 const {context,gain}=session;
 const now=context.currentTime;
 if(session.arrival!==null)session.lead=Math.min(.9,Math.max(session.lead,now-session.arrival+.07));
 session.arrival=now;
 const bytes=new Uint8Array(session.pending.length+value.length);
 bytes.set(session.pending);
 bytes.set(value,session.pending.length);
 const size=bytes.length-bytes.length%2;
 if(size<liveBlock){session.pending=bytes;return false;}
 session.pending=bytes.slice(size);
 if(session.next<now+.015)session.next=now+session.lead;
 const ahead=session.next-now;
 const room=Math.max(0,Math.floor((liveMaxQueue-ahead)*rate));
 const count=Math.min(size/2,room);
 if(!count)return false;
 const buffer=context.createBuffer(1,count,rate);
 const channel=buffer.getChannelData(0), pcm=new DataView(bytes.buffer,size-count*2,count*2);
 for(let i=0;i<count;i++)channel[i]=pcm.getInt16(i*2,true)/32768;
 const source=context.createBufferSource();
 const speed=ahead>session.lead+.13?1.002:ahead<session.lead-.05?.998:1;
 source.buffer=buffer;source.playbackRate.value=speed;source.connect(gain);source.start(session.next);
 session.next+=buffer.duration/speed;
 return true;
}
function stopLiveAudio(message=''){
 const session=liveSession;
 liveSession=null;
 if(session){session.request.abort();void session.context.close().catch(()=>{});}
 liveButton.textContent=t('Ascolta audio RX');
 liveButton.setAttribute('aria-pressed','false');
 liveStatus.textContent=message;
}
el('audio-volume').oninput=event=>{
 if(liveSession)liveSession.gain.gain.value=Number(event.target.value)/100;
};
liveButton.onclick=async()=>{
 if(liveSession){stopLiveAudio();return;}
 const Audio=window.AudioContext||window.webkitAudioContext;
 if(!Audio){liveStatus.textContent='Audio Web non disponibile.';return;}
 const context=new Audio({latencyHint:'interactive'});
 const gain=context.createGain();
 gain.gain.value=Number(el('audio-volume').value)/100;
 gain.connect(context.destination);
 const session={context,gain,request:new AbortController(),pending:new Uint8Array(0),next:0,lead:liveLead,arrival:null};
 liveSession=session;
 liveButton.textContent=t('Ferma audio RX');
 liveButton.setAttribute('aria-pressed','true');
 liveStatus.textContent='In attesa di audio USB…';
 try{
  await context.resume();
  const response=await fetch('/audio-live',{cache:'no-store',signal:session.request.signal});
  if(!response.ok||!response.body)throw Error('Flusso audio non disponibile');
  const reader=response.body.getReader();
  while(liveSession===session){
   const {value,done}=await reader.read();
   if(done)throw Error('Flusso audio interrotto');
   if(liveSession!==session)break;
   if(scheduleLiveAudio(session,value)&&liveStatus.textContent!=='Audio USB in diretta')
    liveStatus.textContent='Audio USB in diretta';
  }
 }catch(error){
  if(liveSession===session)stopLiveAudio(error.message||'Audio RX interrotto');
 }
};
window.addEventListener('pagehide',()=>stopLiveAudio());
const trace=el('spectrum'), falls=el('waterfall');
async function centerRtty(event){
 const s=currentState;
 if(!s?.hz || s.rfHz!=null || s.transmitting || s.ft8TxBusy || radioBusy ||
    (s.mode!=='RTTY'&&s.mode!=='RTTYR'))return;
 const bounds=event.currentTarget.getBoundingClientRect();
 const selected=Math.round((event.clientX-bounds.left)/bounds.width*audioWidth);
 const target=2125+(s.rttyShift||170)/2;
 const offset=(target-selected)*(s.mode==='RTTYR'?-1:1);
 const hz=s.hz+offset;
 const status=el('rtty-center-status');
 if(hz<30000||hz>74800000){status.textContent=t('Frequenza fuori intervallo');return;}
 status.textContent=await radioCommand('/tune',{hz,digital:s.mode})?
  selected+' → '+target+' Hz · VFO '+(offset>0?'+':'')+offset+' Hz':el('feedback').textContent;
}
trace.addEventListener('click',centerRtty);
falls.addEventListener('click',centerRtty);
falls.addEventListener('click',event=>{
 if(!currentState?.ft8||currentState.mode!=='PKTUSB'||currentState.transmitting||
    (followCQTone.checked&&!currentState.ft8TxBusy))return;
 const bounds=falls.getBoundingClientRect();
 const tone=Math.round((event.clientX-bounds.left)/bounds.width*audioWidth);
 if(!validTxTone(tone)){
  el('ft8-tone-note').textContent='Scegli un punto tra '+txTone.min+' e '+txTone.max+' Hz sul waterfall.';
  return;
 }
 followCQTone.checked=false;
 manualTone=String(tone);
 el('ft8-tx-panel').open=true;
 updateTxTone();
 void setWaitingTone(tone);
});
const traceContext=trace.getContext('2d'), fallContext=falls.getContext('2d');
const fftReal=new Float32Array(fftSize), fftImag=new Float32Array(fftSize);
const hann=Float32Array.from(fftReal,(_,i)=>.5-.5*Math.cos(2*Math.PI*i/(fftSize-1)));
const row=fallContext.createImageData(falls.width,1);
const waterfallPalette=Array.from({length:256},(_,index)=>{
 const low=index<112, ratio=low?index/112:(index-112)/143;
 const start=low?[9,16,47]:[32,60,241];
 const end=low?[32,60,241]:[255,241,189];
 return [...start.map((value,channel)=>Math.round(value+(end[channel]-value)*ratio)),255];
});
let sequence='';
const plotLevel=el('plot-level');

let cwLevels=null, cwLevelsAt=0, skimmerPick=0, skimmerRevision=null;
function updateSkimmerControls(s){
 const active=s.cwSkimmer&&(s.mode==='CW'||s.mode==='CWR');
 const tones=s.cwSkimmerTones||[];
 // Keep a pending local pick until a client commits a tone or explicitly selects Auto.
 if(!active||skimmerRevision!==s.cwSkimmerRevision){
  skimmerRevision=active?s.cwSkimmerRevision:null;
  skimmerPick=active&&tones.some(Boolean)?s.cwSkimmerChannel||1:0;
 }
 el('cw-skimmer-auto').setAttribute('aria-pressed',String(!skimmerPick&&!tones.some(Boolean)));
 for(const n of [1,2])el('cw-skimmer-pick'+n).setAttribute('aria-pressed',String(skimmerPick===n));
 const selected=tones[skimmerPick-1];
 const hz=selected&&((s.cwSkimmerRows||[]).find(row=>row.channel===skimmerPick)?.hz??selected);
 const label=skimmerPick?'CW'+skimmerPick+' · '+(hz?hz+' Hz':'seleziona il picco'):'';
 const status=el('cw-skimmer-pick-status');
 if(status.textContent!==label)status.textContent=label;
}
function cwPeak(levels){
 if(!levels||performance.now()-cwLevelsAt>=600)return null;
 const step=rate/fftSize, start=Math.ceil(350/step), end=Math.floor(1100/step);
 const band=levels.slice(start,end+1);
 const index=start+band.indexOf(Math.max(...band));
 const floor=band.sort((a,b)=>a-b)[Math.floor(band.length/2)];
 if(levels[index]-floor<12)return null;
 const before=levels[index-1], peak=levels[index], after=levels[index+1];
 const curvature=before-2*peak+after;
 const offset=curvature<0?Math.max(-.5,Math.min(.5,.5*(before-after)/curvature)):0;
 return Math.round((index+offset)*step);
}
async function centerCw(tone){
 const state=currentState;
 if(!state?.hz || !trace.hasAttribute('data-cw') || radioBusy)return;
 const status=el('cw-center-status');
 if(state.transmitting||state.rfHz!=null){status.textContent=t('Centratura CW solo in RX, fuori TRV');return;}
 if(state.cwSkimmer){
  await radioCommand('/cw-skimmer-tone',{channel:skimmerPick||1,hz:tone});
  return;
 }
 if(tone===null){status.textContent=t('Nessun tono CW netto tra 350 e 1100 Hz');return;}
 if(state.cwAfc){
  await radioCommand('/cw-afc-tone',{hz:tone,vfo:state.hz});
  return;
 }
 const pitch=state.cwPitchHz??600;
 if(Math.abs(tone-pitch)<=3){status.textContent='Tono già centrato a '+pitch+' Hz';return;}
 if(!state.cwSide){status.textContent='Lato CW in attesa di lettura CI-V';return;}
 const sign=state.cwSide==='USB' ? 1 : -1;
 const hz=state.hz+sign*(tone-pitch);
 if(hz<30000 || hz>74800000){status.textContent=t('Frequenza fuori intervallo');return;}
 cwLevels=null;
 status.textContent=await radioCommand('/tune',{hz})?tone+' → '+pitch+' Hz':el('feedback').textContent;
}
el('cw-reverse').onclick=()=>{
 const state=currentState;
 if(!['CW','CWR'].includes(state?.mode)||state.transmitting||state.ft8TxBusy||state.mskTxBusy)return;
 cwLevels=null;
 void radioCommand('/mode',{mode:state.mode==='CW'?'CWR':'CW'});
};
el('cw-pitch').onchange=event=>{cwLevels=null;void radioCommand('/cw-pitch',{hz:Number(event.target.value)});};
el('cw-auto').onclick=()=>void radioCommand('/cw-afc',{enabled:!currentState?.cwAfc});
el('cw-clear').onclick=()=>void radioCommand('/cw-clear',{});
el('cw-skimmer-toggle').onclick=()=>void radioCommand('/cw-skimmer',{enabled:!currentState?.cwSkimmer});
el('cw-ai').onclick=()=>void radioCommand('/cw-ai',{enabled:!currentState?.cwAi});
for(const n of [1,2])el('cw-skimmer-pick'+n).onclick=()=>{skimmerPick=n;updateSkimmerControls(currentState);};
el('cw-skimmer-auto').onclick=()=>void radioCommand('/cw-skimmer-tone',{channel:0});
trace.addEventListener('click',event=>{
 const bounds=trace.getBoundingClientRect();
 void centerCw(Math.round((event.clientX-bounds.left)/bounds.width*audioWidth));
});
falls.addEventListener('click',event=>{
 if(!(currentState?.cwSkimmer||currentState?.cwAfc)||!trace.hasAttribute('data-cw'))return;
 const bounds=falls.getBoundingClientRect();void centerCw(Math.round((event.clientX-bounds.left)/bounds.width*audioWidth));
});
try{
 const saved=localStorage.getItem('ic7300-plot-level');
 if(saved!==null)plotLevel.value=saved;
}catch(e){/* The control also works without browser storage. */}
function showPlotLevel(){
 el('plot-level-value').textContent=Number(plotLevel.value).toLocaleString('it-IT',{signDisplay:'exceptZero'})+' dB';
}
plotLevel.addEventListener('input',()=>{
 showPlotLevel();
 try{localStorage.setItem('ic7300-plot-level',plotLevel.value);}catch(e){/* Optional persistence. */}
});
showPlotLevel();
function spectrum(samples){
 let peak=0;
 for(let i=0,j=0;i<fftSize;i++){
  const sample=samples.getInt16(i*2,true);
  peak=Math.max(peak,Math.abs(sample));
  fftReal[j]=sample*hann[i]/32768;
  fftImag[j]=0;
  let bit=fftSize>>1;
  while(j&bit){j^=bit;bit>>=1;}
  j^=bit;
 }
 const meter=el('pcm-level'), clipped=peak>=32767;
 meter.toggleAttribute('data-clipped',clipped);
 meter.textContent=clipped?'Ingresso USB saturo':peak?'Picco USB '+Math.round(20*Math.log10(peak/32768))+' dBFS':'Ingresso USB silenzioso';
 for(let size=2;size<=fftSize;size*=2){
  for(let k=0;k<size/2;k++){
   const angle=-2*Math.PI*k/size,c=Math.cos(angle),s=Math.sin(angle);
   for(let i=k;i<fftSize;i+=size){
    const j=i+size/2,r=fftReal[j]*c-fftImag[j]*s,q=fftReal[j]*s+fftImag[j]*c;
    fftReal[j]=fftReal[i]-r;fftImag[j]=fftImag[i]-q;
    fftReal[i]+=r;fftImag[i]+=q;
   }
  }
 }
 const bins=1+Math.floor(audioWidth*fftSize/rate);
 return Array.from({length:bins},(_,i)=>20*Math.log10(Math.max(1e-8,4*Math.hypot(fftReal[i],fftImag[i])/fftSize)));
}
function draw(samples){
 const levels=spectrum(samples), sorted=levels.slice().sort((a,b)=>a-b);
 const gain=Number(plotLevel.value), width=trace.width;
 const cw=trace.hasAttribute('data-cw');
 let toneBin=-1;
 let floor=sorted[Math.floor(sorted.length*.45)];
 if(cw){
  cwLevels=levels;cwLevelsAt=performance.now();
  const binHz=rate/fftSize;
  const cwPeakLevel=Math.max(...levels.slice(Math.ceil(350/binHz),Math.floor(1100/binHz)+1));
  // Keep the CW reference independent of the display gain.
  floor=Math.max(floor,cwPeakLevel-42);
  const pitch=(currentState?.cwAfc?currentState.cwAfcDecodeHz:null)??currentState?.cwPitchHz??600;
  const start=Math.ceil((pitch-100)/binHz), end=Math.floor((pitch+100)/binHz);
  const nearby=levels.slice(start,end+1);
  const held=currentState?.cwAfc && currentState?.cwAfcDecodeHz!=null;
  const lo=held?Math.ceil((pitch-10)/binHz):start,hi=held?Math.floor((pitch+10)/binHz):end;
  const local=levels.slice(lo,hi+1);
  const peak=lo+local.indexOf(Math.max(...local));
  const neighbors=nearby.filter((_,index)=>Math.abs((start+index-peak)*binHz)>=30).sort((a,b)=>a-b);
  if(!currentState?.cwSkimmer&&neighbors.length&&levels[peak]>levels[peak-1]&&levels[peak]>levels[peak+1]&&levels[peak]-neighbors[Math.floor(neighbors.length/2)]>=7)toneBin=peak;
 }
 traceContext.fillStyle='#0b1722';traceContext.fillRect(0,0,width,trace.height);
 traceContext.strokeStyle='#30485a';traceContext.beginPath();
 for(let n=1;n<4;n++){const x=width*n/4;traceContext.moveTo(x,0);traceContext.lineTo(x,trace.height);}
 traceContext.stroke();traceContext.strokeStyle='#ff9575';traceContext.beginPath();
 for(let x=0;x<width;x++){
  const bin=Math.round(x*(levels.length-1)/(width-1));
  const scaled=(levels[bin]-floor+4+gain)/44;
  const compressed=cw&&scaled>.72?.72+.26*(1-Math.exp(-((scaled-.72)/.28))):scaled;
  const level=Math.max(0,Math.min(1,compressed));
  const y=2+(1-level)*(trace.height-5);
  if(x)traceContext.lineTo(x,y);else traceContext.moveTo(x,y);
  if(bin===toneBin&&level>=.12){
   row.data.set([Math.round(115+140*level),Math.round(85+145*level),Math.round(22+77*level),255],x*4);
  }else row.data.set(waterfallPalette[Math.round(level*255)],x*4);
 }
 traceContext.stroke();
 if(trace.hasAttribute('data-cw')&&!currentState?.cwSkimmer){
  const pitch=(currentState?.cwAfc?currentState.cwAfcDecodeHz:null)??currentState?.cwPitchHz??600;
  const x=pitch/audioWidth*(width-1);
  traceContext.strokeStyle='#ffcf73';
  traceContext.beginPath();traceContext.moveTo(x,2);traceContext.lineTo(x,trace.height-2);traceContext.stroke();
  traceContext.fillStyle='#ffcf73';traceContext.font='12px monospace';
  traceContext.fillText(pitch+' Hz',x+5,14);
 }
 fallContext.drawImage(falls,0,0,width,falls.height-1,0,1,width,falls.height-1);
 fallContext.putImageData(row,0,0);
}
let lastAntennaResult;
el('antenna-menu-open').addEventListener('click',()=>el('antenna-menu').showModal());
el('antenna-compare').addEventListener('click',async ()=>{
 try{
  const response=await fetch('/antenna-tune',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({action:'compare'})});
  const result=await response.json();
  el('antenna-result').textContent=result.message||result.error;
 }catch(error){el('antenna-result').textContent='Confronto SWR non disponibile.';}
});
el('antenna-baseline').addEventListener('click',async ()=>{
 if(!confirm("Misurare lo SWR? La radio emetterà una portante RTTY di circa 3 secondi alla potenza RF impostata. Verifica antenna e frequenza libera."))return;
 try{
  const response=await fetch('/antenna-tune',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({action:'baseline',confirmed:true})});
  const result=await response.json();
  el('antenna-result').textContent=result.message||result.error;
 }catch(error){el('antenna-result').textContent='Misura SWR non disponibile.';}
});
el('antenna-tuner').addEventListener('click',async ()=>{
 const button=el('antenna-tuner');
 button.disabled=true;
 try{
  const response=await fetch('/antenna-tune',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({action:'disable'})});
  const result=await response.json();
  el('antenna-result').textContent=result.message||result.error;
 }catch(error){el('antenna-result').textContent='Stato accordatore non disponibile.';}
 finally{button.disabled=false;}
});
el('antenna-tune').addEventListener('click',async ()=>{
 if(!confirm("Avviare l’accordatore? La radio emetterà una portante. Verifica antenna e frequenza libera."))return;
 const button=el('antenna-tune');
 button.disabled=true;
 button.textContent='TUNE…';
 try{
  const response=await fetch('/antenna-tune',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({confirmed:true})});
  const result=await response.json();
  el('antenna-result').textContent=result.message||result.error;
 }catch(error){el('antenna-result').textContent='Esito accordatura non disponibile: verifica la radio.';}
 finally{button.textContent=currentState?.antennaOn===false?'Inserisci e accorda':'Avvia accordatura';button.disabled=false;}
});
async function followAudio(){
 const started=performance.now();
 const controller=new AbortController();
 const timeout=setTimeout(()=>controller.abort(),600);
 try{
  const response=await fetch('/spectrum-pcm',{cache:'no-store',signal:controller.signal});
  const active=response.headers.get('X-FT8-Active')==='1';
  const current=response.headers.get('X-PCM-Sequence');
  const [previewSlot,previewMessages=[]]=JSON.parse(response.headers.get('X-FT8-Preview')||'[]');
  const preview=el('ft8-preview');
  const previewRows=previewMessages.filter(message=>!cqOnly||message.startsWith('CQ '));
  const previewText=previewRows.length?'FT8 rapido · '+previewSlot+' UTC · '+previewRows.slice(0,6).join(' | '):'';
  if(preview.textContent!==previewText)preview.textContent=previewText;
  preview.hidden=!previewText;
  const slot=active?response.headers.get('X-FT8-Slot'):null;
  const seconds=active?Number(response.headers.get('X-FT8-Elapsed')||0):0;
  const period=Number(response.headers.get('X-RX-Slot-Seconds')||15);
  el('ft8-progress-panel').hidden=!active;
  el('ft8-progress').max=period;
  el('ft8-progress').value=seconds;
  el('ft8-timer').textContent=seconds.toFixed(1).replace('.',',')+' / '+period.toFixed(1).replace('.',',')+' s';
  el('ft8-slot').textContent=slot?'Slot '+slot+' UTC':'Attesa slot UTC';
  const clockOffset=el('ft8-clock-offset');
  const host=Date.parse(response.headers.get('Date')||currentState?.utc);
  const slotStart=Number.isFinite(host)&&slot
   ? Date.parse(new Date(host).toISOString().slice(0,10)+'T'+slot+'Z') : NaN;
  if(Number.isFinite(slotStart)&&currentState?.digitalMode==='FT8'){
   const day=86400;
   const delta=(((host-slotStart)/1000-seconds+day/2)%day+day)%day-day/2;
   const rounded=Math.round(delta);
   clockOffset.textContent='Scarto RX ≈ '+(rounded>=0?'+':'')+rounded+' s';
  }else clockOffset.textContent='';
  if(response.ok && current && current!==sequence){
   const bytes=await response.arrayBuffer();
   if(bytes.byteLength===fftSize*2){draw(new DataView(bytes));sequence=current;}
  }
 }catch(e){/* The next poll can resume after a temporary disconnection. */}
 finally{clearTimeout(timeout);}
 setTimeout(followAudio,Math.max(0,35-(performance.now()-started)));
}
followAudio();
const rfPanel=el('rf-panel'), rfSpectrum=el('rf-spectrum'), rfWaterfall=el('rf-waterfall');
const rfTrace=rfSpectrum.getContext('2d'), rfFall=rfWaterfall.getContext('2d');
const rfRow=rfFall.createImageData(rfWaterfall.width,1);
let rfSequence, rfRange, rfTuneFrame, rfTuning=false;
const rfHistory=document.createElement("canvas");rfHistory.width=rfWaterfall.width;rfHistory.height=rfWaterfall.height;
const rfHistoryContext=rfHistory.getContext("2d");
const rfTuneStatus=el('rf-tune-status');
for(const canvas of [rfSpectrum,rfWaterfall]){
 canvas.style.cursor='crosshair';
 canvas.addEventListener('click',async event=>{
  const frame=rfTuneFrame;
  if(rfTuning)return;
  if(!frame || performance.now()-frame.at>2500){
   rfTuneStatus.textContent='Attendi un frame RF aggiornato.';
   return;
  }
  const rect=canvas.getBoundingClientRect();
  if(!rect.width)return;
  const fraction=Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width));
  const hz=Math.round(frame.low+(frame.high-frame.low)*fraction);
  rfTuning=true;
  try{
   const response=await fetch('/rf-tune',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({hz,low:frame.low,high:frame.high})});
   const result=await response.json();
   if(!response.ok)throw new Error(result.error||result.message||'Sintonia non riuscita.');
   rfTuneStatus.textContent='VFO confermato a '+(result.hz/1e6).toFixed(6)+' MHz';
  }catch(error){rfTuneStatus.textContent=error.message;}
  finally{rfTuning=false;}
 });
}
function drawRf(frame){
 const {low,high,levels}=frame, w=rfSpectrum.width, h=rfSpectrum.height;
 if(rfRange){
  const [oldLow,oldHigh]=rfRange, span=high-low, oldSpan=oldHigh-oldLow;
  if(oldHigh<=low||oldLow>=high||oldSpan!==span){rfFall.clearRect(0,0,w,rfWaterfall.height);rfRange=[low,high];}
  else{
   const shift=Math.round((oldLow-low)*w/span);
   if(shift){rfHistoryContext.clearRect(0,0,w,rfHistory.height);rfHistoryContext.drawImage(rfWaterfall,0,0);rfFall.clearRect(0,0,w,rfWaterfall.height);rfFall.drawImage(rfHistory,shift,0);rfRange=[oldLow+shift*span/w,oldHigh+shift*span/w];}
  }
 }else rfRange=[low,high];
 [...el('rf-scale').children].forEach((label,i)=>{
  label.textContent=((low+(high-low)*i/2)/1e6).toFixed(4)+' MHz';
 });
 rfTrace.fillStyle='#0b1722';rfTrace.fillRect(0,0,w,h);
 rfTrace.strokeStyle='#ff9575';rfTrace.beginPath();
 for(let x=0;x<w;x++){
  const level=levels[Math.round(x*(levels.length-1)/(w-1))]/160;
  const y=2+(1-level)*(h-5);
  if(x===0)rfTrace.moveTo(x,y);else rfTrace.lineTo(x,y);
  rfRow.data.set(waterfallPalette[Math.round(Math.max(0,Math.min(1,level))*255)],4*x);
 }
 rfTrace.stroke();
 const vfo=currentState?.hz;
 if(vfo>=low && vfo<=high){
  const x=(vfo-low)/(high-low)*(w-1);
  rfTrace.strokeStyle='#ffcf73';rfTrace.beginPath();rfTrace.moveTo(x,0);rfTrace.lineTo(x,h);rfTrace.stroke();
 }
 rfFall.drawImage(rfWaterfall,0,0,w,rfWaterfall.height-2,0,2,w,rfWaterfall.height-2);
 rfFall.putImageData(rfRow,0,0);rfFall.putImageData(rfRow,0,1);
}
let rfTimer,rfRequest;
function rfVisible(){
 return rfPanel.open && !document.hidden && !spotDialog.open && rfSpectrum.getClientRects().length>0;
}
function stopRf(){
 clearTimeout(rfTimer);
 rfTimer=null;
 rfRequest?.abort();
 rfRequest=null;
 rfTuneFrame=null;
}
async function followRf(){
 rfTimer=null;
 if(!rfVisible() || rfRequest)return;
 const request=rfRequest=new AbortController();
 try{
  const response=await fetch('/rf-scope',{cache:'no-store',signal:request.signal});
  const data=await response.json();
  if(request!==rfRequest || !rfVisible())return;
  el('rf-status').textContent=data.status;
  if(data.frame && data.sequence!==rfSequence){drawRf(data.frame);rfSequence=data.sequence;}
  rfTuneFrame=data.frame && data.frame.high>data.frame.low
   ? {low:data.frame.low,high:data.frame.high,at:performance.now()} : null;
 }catch(e){
  if(request===rfRequest){rfTuneFrame=null;el('rf-status').textContent='Panorama RF non raggiungibile';}
 }finally{
  if(request===rfRequest){
   rfRequest=null;
   if(rfVisible())rfTimer=setTimeout(followRf,850);
  }
 }
}
function syncRf(){
 if(!rfVisible())stopRf();
 else if(!rfRequest && !rfTimer)followRf();
}
rfPanel.addEventListener('toggle',syncRf);
document.addEventListener('visibilitychange',syncRf);
window.addEventListener('pagehide',stopRf);
window.addEventListener('pageshow',syncRf);
new MutationObserver(syncRf).observe(spotDialog,{attributes:true,attributeFilter:['open']});
if(window.ResizeObserver)new ResizeObserver(syncRf).observe(rfSpectrum);
syncRf();
</script>"""


def flag_png(rgb565):
    """Convert the 12 × 8 RGB565 icons used by 1.42DYE into PNG."""
    data = bytearray()
    for y in range(8):
        data.append(0)
        for x in range(12):
            color, = struct.unpack_from("<H", rgb565, 2 * (y * 12 + x))
            data.extend(((color >> 11) * 255 // 31, ((color >> 5) & 63) * 255 // 63,
                         (color & 31) * 255 // 31))

    def chunk(name, payload):
        return struct.pack(">I", len(payload)) + name + payload + struct.pack(">I", zlib.crc32(name + payload))

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 12, 8, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(data)) + chunk(b"IEND", b""))
    return base64.b64encode(png).decode("ascii")


PAGE = PAGE.replace("__PACKET_PRESETS__", json.dumps({
    mode: [(label, hz, f"{hz/1e6:.6f}") for label, hz in presets]
    for mode, presets in ic7300_aprs.PRESETS.items()
}))
PAGE = PAGE.replace("__JS8_PRESETS__", json.dumps([(label,hz,display_mhz(hz)) for label,hz in ic7300_js8.PRESETS]))
PAGE = PAGE.replace("__FT4_PRESETS__", json.dumps([(label, hz, display_mhz(hz)) for label, hz in FT4_BANDS]))
PAGE = PAGE.replace("__RTTY_PRESETS__", json.dumps([(label, hz, display_mhz(hz)) for label, hz in RTTY_BANDS]))
PAGE = PAGE.replace("__WSPR_PRESETS__", json.dumps([(label, hz, display_mhz(hz)) for label, hz in WSPR_BANDS]))
PAGE = PAGE.replace("__MSK144_PRESETS__", json.dumps([(label, hz, display_mhz(hz)) for label, hz in MSK144_BANDS]))
PAGE = PAGE.replace("__RBN_BANDS__", json.dumps(RBN_BANDS)).replace("__RBN_SPEEDS__", json.dumps(list(RBN_SPEEDS)))
PAGE = PAGE.replace("__SSTV_PRESETS__", json.dumps([(label, hz, display_mhz(hz)) for label, hz in SSTV_BANDS]))


def slot_label(slot):
    utc = dt.datetime.fromtimestamp(slot, dt.timezone.utc)
    return utc.strftime("%H:%M:%S") + (".5" if utc.microsecond else "")


def decode_wspr_rows(output):
    for line in output.splitlines():
        match = WSPR_DECODE.match(line.strip())
        if not match:
            continue
        db, delay, frequency, payload = match.groups()
        fields = payload.split()
        if len(fields) not in (2, 3) or not re.fullmatch(r"[+-]?\d+", fields[-1]):
            continue
        dbm = int(fields[-1])
        if not 0 <= dbm <= 60:
            continue
        mw = 10 ** (dbm / 10)
        digits = 1 - dbm // 10
        mw = f"{round(mw, digits):.{max(0, digits)}f}"
        if "." in mw:
            mw = mw.rstrip("0").rstrip(".")
        power = f"{float(mw) / 1000:g} W" if dbm >= 30 else f"{mw} mW"
        yield db, delay, frequency, " ".join(fields) + f" dBm · {power}"


class CWDecoder:
    """One adaptive detector per CW tone, shared by single CW and the Skimmer."""

    hop_samples = RATE // 100
    block_samples = 360
    peak_radius_hz = 48
    history_chars = 480  # allow two stations to exchange overs before repeating IDs
    alphabet = dict(zip(
        ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. ----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----.".split(),
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
    ))

    alphabet.update({"-..-.": "/", ".-.-.-": ".", "--..--": ",", "..--..": "?", "-...-": "=", ".-.-.": "+"})

    def __init__(self, pitch=600, history=""):
        self.mark_lengths = collections.deque(maxlen=16)
        self.dash_lengths = collections.deque(maxlen=8)
        self.element_gaps = collections.deque(maxlen=12)
        self.letter_gaps = collections.deque(maxlen=12)
        self.char_limit = 11
        self.word_limit = 27
        self.slow_marks = collections.deque(maxlen=4)
        self.slow_timing = False
        self.dot = 6.0
        self.speed = None
        # Only completed letters survive a retune, never a partial Morse element.
        self.text = history[-self.history_chars:]
        self.channel = None
        self.monitor_window = np.hanning(1440)
        self.monitor_hz = np.fft.rfftfreq(2048, 1/RATE)
        self.pitch = None
        self._parsed_key = None
        self.set_pitch(pitch)

    def clear_text(self):
        self.text = ""
        self._parsed_key = None
        self._reset_signal()

    def readout(self, own=""):
        # Audio arrives at 50 Hz. Reparse only when this channel's text changes.
        key = (self.text, own)
        if self._parsed_key != key:
            self._parsed = cw_parse_calls(*key)
            self._parsed_key = key
        return self._parsed

    def _reset_signal(self):
        self.pending = bytearray()
        self.envelope = collections.deque(maxlen=200)
        self.levels = (0.0, 0.0)
        self.level_counter = 0
        self.fast_peak = 0.0
        self.detections = collections.deque((False, False), maxlen=3)
        self.key = False
        self.run = 0
        self.symbols = ""
        self.monitor = bytearray()
        self.spectra = collections.deque(maxlen=7)
        self.detected = False
        self.crowded = False
        self.acquired = False
        self.acquisition_marks = 0
        self.acquisition_text = ""

    def set_pitch(self, pitch):
        """Move the coherent filter with software AFC, preserving Morse timing."""
        if pitch == self.pitch:
            return
        if self.pitch is None or abs(pitch - self.pitch) > self.peak_radius_hz:
            # Beyond the previous peak search band, discard that tone's levels
            # and partial character. Small AFC corrections keep both intact.
            self._reset_signal()
        self.envelope_bank = np.hanning(self.block_samples) * np.exp(
            -2j * np.pi * pitch * np.arange(self.block_samples) / RATE)
        self.pitch = pitch

    @property
    def wpm(self):
        return self.speed

    def qualify(self, pcm):
        self.monitor.extend(pcm)
        if len(self.monitor) < 2880:
            return self.detected
        while len(self.monitor) >= 2880:
            x = np.frombuffer(bytes(self.monitor[:2880]), dtype="<i2")
            self.spectra.append(abs(np.fft.rfft(x * self.monitor_window, n=2048)) ** 2)
            del self.monitor[:1440]
        if len(self.spectra) < 7:
            return False
        spectrum = np.mean(self.spectra, axis=0)
        hz = self.monitor_hz
        candidates = np.flatnonzero(abs(hz-self.pitch) <= self.peak_radius_hz)
        peak = candidates[np.argmax(spectrum[candidates])]
        flank = (abs(hz-hz[peak]) >= 28) & (abs(hz-self.pitch) <= 105)
        ratio = spectrum[peak] / max(1.0, np.median(spectrum[flank]))
        # Nearby keying sidebands call for a firmer threshold.
        outside = (abs(hz - self.pitch) >= 55) & (abs(hz - self.pitch) <= 115)
        self.crowded = np.max(spectrum[outside]) > .12 * spectrum[peak]
        # A filtered noise burst can pass the fast detector. Require a narrow
        # peak across several longer observations before accepting marks.
        self.detected = ratio >= (9 if self.detected else 16) and abs(hz[peak]-self.pitch) < 32
        return self.detected

    def feed(self, pcm):
        qualified = self.qualify(pcm)
        self.pending.extend(pcm)
        size = self.block_samples * 2
        hop = self.hop_samples * 2
        # Retain the first marks while the narrow-band detector warms up.
        if len(self.spectra) < 7 or len(self.pending) < size:
            return self.text
        samples = np.frombuffer(bytes(self.pending), dtype="<i2")
        windows = np.lib.stride_tricks.sliding_window_view(samples, self.block_samples)[::self.hop_samples]
        levels = abs(windows @ self.envelope_bank)
        if not self.envelope:
            self.envelope.extend(levels[:40])
        for level in levels:
            self.envelope.append(float(level))
            self.level_counter += 1
            if self.level_counter % 5 == 0:
                ordered = sorted(self.envelope)
                self.levels = (ordered[len(ordered)//8], ordered[int((len(ordered)-1)*0.85)])
            floor, peak = self.levels
            # A new station can be much louder than the previous 2 s of audio.
            self.fast_peak = max(float(level), self.fast_peak * .99)
            if self.crowded:
                peak = max(peak, .82 * self.fast_peak)
                gain = .16 if self.key else .24
            else:
                # A clear channel tolerates deeper fades between strong marks.
                gain = .075 if self.key else .115
            threshold = max(floor + (peak-floor)*gain, min(floor*3, floor+(peak-floor)*(.30 if self.key else .44)))
            self.detections.append(qualified and len(self.envelope) > 25
                                   and peak > max(1.7*floor, 1.0) and level > threshold)
            self.tick(sum(self.detections) >= 2)
        del self.pending[:len(windows)*hop]
        return self.text

    def update_spacing(self):
        # A strong envelope lengthens marks and shortens the gaps between them.
        # Measure those gaps independently of the dash-derived speed, per tone.
        gap = statistics.median(self.element_gaps) if len(self.element_gaps) >= 4 else self.dot
        self.char_limit = max(1.45 * self.dot, min(2.05 * self.dot, 1.83 * gap))
        units = 4.0 if self.dot < 5.4 else 4.5 if self.dot < 7 else 4.85
        self.word_limit = units * self.dot
        # At slow speeds, deliberately extended letter spacing (Farnsworth)
        # can exceed a normal word gap. Require several such gaps before adapting.
        if self.dot > 6.8 and len(self.letter_gaps) >= 6:
            letters = statistics.median(self.letter_gaps)
            if letters > 3.7 * self.dot:
                self.word_limit = max(self.word_limit, min(6.5 * self.dot, 1.35 * letters))

    def tick(self, key):
        if key and not self.key:
            if self.symbols and 1 <= self.run < self.char_limit:
                self.element_gaps.append(self.run)
            elif self.acquired and self.char_limit <= self.run <= 5.5 * self.dot:
                self.letter_gaps.append(self.run)
            self.run = 0
        elif not key and self.key:
            if 30 <= self.run <= 75 and not self.slow_timing:
                self.slow_marks.append(self.run)
                if len(self.slow_marks) >= 2 and max(self.slow_marks) <= 1.25 * min(self.slow_marks):
                    self.dot = statistics.median(self.slow_marks) / 3
                    self.slow_timing = True
                    self.mark_lengths.clear()
                    self.dash_lengths.clear()
                    self.element_gaps.clear()
                    self.letter_gaps.clear()
                    self.symbols = ""
                    self.acquisition_text = ""
                    self.acquisition_marks = 0
                    self.acquired = False
            if 2 <= self.run <= (75 if self.slow_timing else 45):
                self.acquisition_marks += 1
                if not self.acquired and self.acquisition_marks >= 4:
                    self.acquired = True
                    if self.text and not self.text.endswith(" ") and not self.acquisition_text.startswith(" "):
                        self.text += " "
                    self.text = (self.text + self.acquisition_text)[-self.history_chars:]
                    self.acquisition_text = ""
                dash = self.run >= 1.95 * self.dot
                estimate = self.run / (3 if dash else 1)
                estimate = max(2, min(25 if self.slow_timing else 15, estimate))
                self.mark_lengths.append(estimate)
                if dash:
                    self.dash_lengths.append(estimate)
                self.dot = statistics.median(self.dash_lengths) if len(self.dash_lengths) >= 3 else statistics.median(self.mark_lengths)
                if len(self.mark_lengths) < 3:
                    # The gate may open halfway through the first dot. A clipped
                    # mark alone must not turn all following dots into dashes.
                    self.dot = max(5.0, self.dot)
                if len(self.mark_lengths) >= 6:
                    speed_dot = statistics.median(self.dash_lengths) if len(self.dash_lengths) >= 3 else self.dot
                    speed = 120 / speed_dot
                    if self.speed is None or abs(speed - self.speed) >= 1.5:
                        self.speed = round(speed)
                self.update_spacing()
                self.symbols = (self.symbols + ("-" if dash else "."))[-8:]
            elif self.run > (75 if self.slow_timing else 45):
                self.symbols = ""
            self.run = 0
        self.key = key
        self.run += 1
        if not key:
            if self.symbols and self.run >= self.char_limit:
                letter = self.alphabet.get(self.symbols)
                # Buffer the first letters until several marks confirm a CW sequence.
                # Single marks from filtered noise must never appear as E or T.
                if self.acquired:
                    self.text = (self.text + (letter or "·"))[-self.history_chars:]
                elif letter:
                    if not self.acquisition_text and self.text and not self.text.endswith(" "):
                        self.acquisition_text = " "
                    self.acquisition_text += letter
                self.symbols = ""
            if self.run >= self.word_limit:
                if self.acquired and self.text and not self.text.endswith(" "):
                    self.text += " "
                elif self.acquisition_text and not self.acquisition_text.endswith(" "):
                    self.acquisition_text += " "
            if self.run >= max(36, 9 * self.dot):
                self.acquired = False
                self.acquisition_marks = 0
                self.acquisition_text = ""


def cw_parse_calls(message, own=""):
    """Recognize repeated IDs or a complete A DE B exchange on this RX stream."""
    text = str(message or "")
    call = r"(?:[A-Z0-9]{1,3}/)?(?:[A-Z]{1,2}|[0-9][A-Z]|[A-Z][0-9])[0-9][A-Z]{1,4}(?:/[A-Z0-9]{1,4})?"
    valid = re.compile(call).fullmatch
    exchange = re.compile(rf"({call})DE({call}(?:KN|K)?)").fullmatch
    # Preserve the input in rawText. Insert separators only at known traffic
    # signals. Never substitute one letter, digit or portable prefix for another.
    endings = ("RRQSL", "RQSL", "QSL", "PSE", "FB", "KN", "K", "DE")
    spans = []
    breaks = set()
    joins = set()

    def candidate(word, offset):
        # A K, KN or DE may be part of a real suffix. Keep all interpretations
        # of this one occurrence together so it can never confirm itself.
        options = [word] if valid(word) else []
        for end in endings:
            if word.endswith(end) and valid(word[:-len(end)]):
                options.append(word[:-len(end)])
        if options:
            spans.append((offset, offset + len(word), options))

    for match in re.finditer(r"[A-Z0-9/·]+", text.upper()):
        # An undecodable suffix is not evidence for a shorter call.
        # Leading noise before a fresh prefix is kept in the original text.
        word = match[0].lstrip("·")
        if not any(ch.isdigit() for ch in word) or "·" in word:
            continue
        start = match.start() + match[0].index(word)
        if not valid(word):
            for intro in ("QSODE", "DE", "NW", "CQ", "QRZ"):
                if not word.startswith(intro):
                    continue
                rest = word[len(intro):]
                if not (valid(rest) or exchange(rest) or any(
                        rest.endswith(e) and valid(rest[:-len(e)]) for e in endings)):
                    continue
                if intro == "QSODE":
                    breaks.add(start + 3)
                start += len(intro)
                breaks.add(start)
                word = rest
                break
        pair = exchange(word)
        if pair:
            breaks.add(start + pair.end(1))
            candidate(pair[1], start)
            candidate(pair[2], start + pair.start(2))
        else:
            candidate(word, start)

    primary = collections.Counter(options[0] for _, _, options in spans)
    counts = collections.Counter()
    exchanges = set()
    previous = None
    for start, end, options in spans:
        name = options[0]
        if len(options) > 1 and primary[name] == 1:
            # Only shorten an otherwise valid call if another token supports it.
            shorter = [v for v in options[1:] if primary[v]]
            if len(shorter) == 1:
                name = shorter[0]
        counts[name] += 1
        # A complete, directed exchange is evidence for *both* IDs, even
        # without a second over. Wait for a real word gap or "=" after B.
        # During live decoding F5O and F5OK are still prefixes of F5OKB.
        if previous and end < len(text) and text[end] in " \r\n\t=":
            first, stop = previous
            if (first != name and text[stop:start].strip().upper() == "DE"
                    and not any(re.fullmatch(r"[RTS]5NN?", v) for v in (first, name))):
                exchanges.add((first, name))
        previous = name, start + len(name)
        if start >= 2 and text[start-2:start].upper() == "DE":
            breaks.add(start)
        if start + len(name) < end:
            breaks.add(start + len(name))
    # Fading can create a word gap before/after the area digit. Accept a split
    # repeat only if this channel already contains the complete ID, the new
    # occurrence is framed by DE or K/KN, and no existing call overlaps it.
    if spans and " " in text:
        for name in list(counts):
            parts = re.fullmatch(r"([A-Z]{1,2})([0-9])([A-Z]{1,4})", name)
            if not parts:
                continue
            pattern = rf"(?<![A-Z0-9/·])({parts[1]} *{parts[2]} *{parts[3]})(KN|K)?(?![A-Z0-9/·])"
            for hit in re.finditer(pattern, text.upper()):
                a, b = hit.span(1)
                if " " not in hit[1] or any(a < stop and b > start for start, stop, _ in spans):
                    continue
                if not hit[2] and not re.search(r"\bDE *$", text[:a].upper()):
                    continue
                joins.update(i for i in range(a,b) if text[i] == " ")
                if hit[2]:
                    breaks.add(b)
                counts[name] += 1
                spans.append((a,b,[name]))
    for pos in sorted(breaks | joins, reverse=True):
        text = text[:pos] + (text[pos+1:] if pos in joins else " " + text[pos:])
    # A later repeat may lose both spaces around DE and gain one at the
    # area digit (e.g. IV3LDUDEF5 OKB). Only re-space that exact known pair.
    if " " in text:
        for first, second in exchanges:
            pieces = re.fullmatch(r"([A-Z]{1,2})([0-9])([A-Z]{1,4})", second)
            if pieces:
                split = rf"{pieces[1]} +{pieces[2]} *{pieces[3]}|{pieces[1]}{pieces[2]} +{pieces[3]}"
                repeat = rf"(?<![A-Z0-9/·]){re.escape(first)} *DE *(?:{split})(?![A-Z0-9/·])"
                text = re.sub(repeat, f"{first} DE {second}", text, flags=re.I)
    own = str(own or "").upper()
    paired = {call for pair in exchanges for call in pair}
    return text, [name for name, count in counts.items()
                  if (count >= 2 or name in paired) and name != own]


def cw_recognized_calls(message, own=""):
    return cw_parse_calls(message, own)[1]


def cw_contact_info(message, calls, own, country_lookup, ag):
    """Keep only the current exchange, independently for each RX stream."""
    known = set(calls or ()) - {str(own or "").upper(), ""}
    if not known:
        return None
    words = re.findall(r"[A-Z0-9/·]+", str(message or "").upper())
    # A new CQ ends the previous conversation, even if the new ID has not
    # yet been repeated. Never pair two unrelated stations heard on one tone.
    start = max((i for i, word in enumerate(words) if word == "CQ"), default=-1)
    words = words[start+1:]
    ids = [w for w in words if w in known]
    if not ids:
        return None
    kind, active = ("CQ" if start >= 0 else "CW"), [ids[-1]]
    if start < 0:
        # A faded DE is not proof of a QSO. Still offer the two recent IDs.
        active = list(dict.fromkeys(reversed(ids)))[:2][::-1]
    for a, sep, b in reversed(list(zip(words, words[1:], words[2:]))):
        if sep == "DE" and a in known and b in known and a != b and ids[-1] in (a, b):
            kind, active = "QSO", [a, b]
            break
    stations = []
    for call in active:
        # Use the portable prefix for the operating country and the base
        # callsign for the QRZ lookup. eQSL AG requires an exact match.
        country, code, flag = country_lookup(call)
        base = max((s for s in call.split("/") if re.fullmatch(
            r"(?:[A-Z]{1,2}|[0-9][A-Z]|[A-Z][0-9])[0-9][A-Z]{1,4}", s)), key=len, default="")
        if base:
            stations.append(dict(call=call, country=country, code=code, flag=flag,
                                 eqsl=call in ag, qrz=base))
    return dict(kind=kind, stations=stations) if stations else None


def cw_contacts_for_state(data, country_lookup, ag):
    """Enrich a response snapshot, without writing into the audio thread's rows."""
    data["cwContacts"] = None
    if data.get("mode") not in ("CW", "CWR") or data.get("transmitting") is not False:
        return
    own = data.get("callsign", "")
    if data.get("cwSkimmer"):
        for key in ("cwSkimmerRows", "cwSkimmerHeld"):
            data[key] = [
                dict(row, contacts=cw_contact_info(row.get("transcript") or row.get("text"),
                                                   row.get("calls"), own, country_lookup, ag))
                for row in data.get(key, [])]
    else:
        data["cwContacts"] = cw_contact_info(data.get("cwText"), data.get("cwRecognizedCalls"),
                                            own, country_lookup, ag)


class CWSkimmer:
    """Track and decode up to four separated CW tones within the received audio passband."""

    max_channels = 4
    scan_samples = RATE // 2
    separation_hz = 150

    def __init__(self, pitch=600, filter_hz=None, manual_tones=()):
        self.pending = bytearray()
        self.channels = {}
        self.window = np.hanning(self.scan_samples)
        self.hz = np.fft.rfftfreq(self.scan_samples, 1 / RATE)
        half_width = filter_hz / 2 if filter_hz else 3000
        self.band = (self.hz >= max(150, pitch - half_width - 50)) & (self.hz <= min(2800, pitch + half_width + 50))
        self.manual = {tone: index+1 for index, tone in enumerate(manual_tones) if tone}
        self.elapsed = 0.0
        self.candidates = {}
        self.shift = 0
        # At most four complete transcripts. A silent channel is not a live marker.
        self.history = {}
        self._held_key = None
        for tone, number in self.manual.items():
            decoder = CWDecoder(tone)
            decoder.channel = number
            self.channels[tone] = (decoder, 0)

    def resume(self, previous, old_hz, new_hz, side):
        """Manual streams follow their button. Auto streams follow the same RF signal."""
        delta = 0
        if old_hz and new_hz and side in ("USB", "LSB"):
            delta = (old_hz - new_hz) * (1 if side == "USB" else -1)
        self.history = {n: (tone + delta, raw) for n, (tone, raw) in previous.history.items()}
        if self.manual:
            saved = self.history
            self.history = {}
            for tone, number in self.manual.items():
                if previous.manual:
                    source = number
                else:
                    source = self.nearest_history(tone, saved)
                if source in saved:
                    _, raw = saved.pop(source)
                    self.channels[tone][0].text = raw
                    self.history[number] = (tone, raw)

    @staticmethod
    def nearest_history(tone, saved):
        # Never assign another station's text solely because a slot became free.
        return min((n for n, (hz, _) in saved.items() if abs(tone - hz) <= 60),
                   key=lambda n: abs(tone - saved[n][0]), default=None)

    def assign_channel(self, decoder):
        used = {d.channel for d, _ in self.channels.values()}
        available = {n: v for n, v in self.history.items() if n not in used}
        number = self.nearest_history(decoder.pitch, available)
        if number is not None:
            decoder.text = available[number][1]
        else:
            number = next((n for n in range(1, self.max_channels + 1)
                           if n not in used and n not in self.history), None)
            if number is None:
                # All slots have old text. Reuse an inactive, distant slot only.
                number = max(available, key=lambda n: abs(available[n][0] - decoder.pitch))
                del self.history[number]
        decoder.channel = number

    def held_rows(self, rows, own=""):
        live = {row["channel"] for row in rows}
        key = (own, tuple((n, raw) for n, (_, raw) in sorted(self.history.items()) if n not in live))
        if self._held_key == key:
            return self._held
        held = []
        for n, raw in key[1]:
            text, calls = cw_parse_calls(raw, own)
            held.append(dict(channel=n, held=True, text=text[-80:], transcript=text, calls=calls))
        self._held_key, self._held = key, held
        return self._held

    def clear_text(self):
        self.history.clear()
        self._held_key, self._held = None, []
        self.pending.clear()
        for decoder, _ in self.channels.values():
            decoder.clear_text()

    def follow_tuning(self, previous, current, side, prior_shift=0):
        """Predict the audio shift from a small operator tuning step. Never write the VFO."""
        if self.manual and previous and current and side in ("USB", "LSB"):
            delta = (previous - current) * (1 if side == "USB" else -1)
            if abs(delta) <= 300 and abs(prior_shift + delta) <= 300:
                self.shift = prior_shift + delta

    def track(self, power):
        # Keys are channel anchors. Only the audio filters and markers move.
        # Half-second FFT, 2 Hz bins. Reject keying sidelobes on quiet bands.
        stable = {}
        minimum = max((self.scan_samples / 4) ** 2, float(power[75:1401].max()) * 1e-5)

        def strongest(centre, radius):
            lo = max(150, centre - radius + 1) // 2
            hi = min(2800, centre + radius) // 2
            peak = lo + int(np.argmax(power[lo:hi+1]))
            if power[peak] <= max(power[peak-1], power[peak+1], minimum):
                return None
            nearby = np.r_[power[peak-60:peak-17], power[peak+18:peak+61]]
            ratio = power[peak] / max(1.0, float(np.median(nearby)))
            return (peak, ratio) if ratio >= 20 else None

        for anchor, (decoder, _) in self.channels.items():
            centre = anchor + self.shift
            if not 150 <= centre <= 2800:
                continue
            best = strongest(centre, 60)
            if self.manual:
                # A distant station must never displace a clear local tone.
                # Stop 15 Hz before the midpoint to the nearest other channel.
                spacing = min((abs(anchor-k) for k in self.channels if k != anchor), default=300)
                radius = min(120, spacing // 2 - 15)
                if radius > 60:
                    far = strongest(centre, radius)
                    if far and far[1] >= 100:
                        # The inner edge can be a keying sideband of the same signal.
                        same_peak = best and abs(far[0] - best[0]) <= 12
                        if not best or same_peak or (best[1] < 100 and power[far[0]] > power[best[0]] * 6):
                            best = far
            if best is None:
                continue
            tone = int(self.hz[best[0]])
            recent = self.candidates.get(anchor, ())
            if recent and abs(tone - recent[-1]) > 4:
                recent = ()
            recent = stable[anchor] = recent[-2:] + (tone,)
            # Confirm a wide reacquisition more strictly than a small correction.
            if len(recent) < (3 if abs(tone-centre) > 60 else 2):
                continue
            target = round(statistics.median(recent))
            if abs(target - decoder.pitch) >= 2:
                decoder.set_pitch(target)
            if not self.manual:
                self.channels[anchor] = (decoder, self.elapsed)
        self.candidates = stable

    def feed(self, pcm, own="", afc=True):
        self.elapsed += len(pcm) / (2 * RATE)
        if not afc:
            self.candidates.clear()
            self.shift = 0
            for tone, (decoder, _) in self.channels.items():
                decoder.set_pitch(tone)
        if afc or not self.manual:
            self.pending.extend(pcm)
        else:
            self.pending.clear()
        while len(self.pending) >= self.scan_samples * 2:
            samples = np.frombuffer(bytes(self.pending[:self.scan_samples * 2]), dtype="<i2")
            del self.pending[:self.scan_samples * 2]
            power = np.square(np.abs(np.fft.rfft(samples * self.window)))
            if self.manual:
                self.track(power)
                continue
            band = self.band
            floor = max(1.0, float(np.median(power[band])))
            peaks = np.flatnonzero(band & (power > 20 * floor))
            peaks = peaks[(power[peaks] > power[peaks - 1]) & (power[peaks] >= power[peaks + 1])]
            for index in sorted(peaks, key=lambda i: power[i], reverse=True):
                tone = int(self.hz[index])
                # Compare with nearby noise, including when the radio uses a narrow CW filter.
                neighbours = (abs(self.hz - tone) >= 35) & (abs(self.hz - tone) <= 165) & band
                local_floor = max(1.0, float(np.median(power[neighbours])))
                if power[index] < 10 * local_floor:
                    continue
                nearest = min(self.channels, key=lambda hz: abs(hz - tone), default=None)
                if nearest is not None and abs(nearest - tone) < self.separation_hz:
                    if abs(nearest - tone) <= 35:
                        decoder, _ = self.channels[nearest]
                        self.channels[nearest] = (decoder, self.elapsed)
                    continue
                if len(self.channels) < self.max_channels:
                    # A shorter analysis window preserves short Morse gaps at higher speeds.
                    self.channels[tone] = (CWDecoder(tone), self.elapsed)
            if afc:
                self.track(power)
            self.channels = {tone: (decoder, seen) for tone, (decoder, seen) in self.channels.items()
                             if self.elapsed - seen < 12}
        rows = []
        for tone, (decoder, _) in sorted(self.channels.items()):
            message = decoder.feed(pcm)
            if self.manual or decoder.detected or message:
                if decoder.channel is None:
                    self.assign_channel(decoder)
                    message = decoder.text
                if message:
                    self.history[decoder.channel] = (decoder.pitch, message)
                display, calls = decoder.readout(own)
                rows.append({"hz": decoder.pitch, "anchorHz": tone, "wpm": decoder.wpm, "text": display[-80:],
                             "transcript": display,
                             "rawText": message[-80:], "calls": calls,
                             "call": calls[-1] if calls else "", "channel": decoder.channel})
        rows.sort(key=lambda row: row['channel'])
        return rows


class Station:
    def __init__(self, port, audio, decoder, baud_file, tx_enabled=False):
        self.port = port
        self.device = audio
        self.decoder = decoder
        self.baud_file = baud_file
        self.locator_file = baud_file.with_name("locator")
        self.callsign_file = baud_file.with_name("ft8-callsign")
        self.adif_file = baud_file.with_name("ic7300-ft8.adi")
        callsign = ""
        try:
            saved_call = self.callsign_file.read_text(encoding="ascii").strip()
            if CALLSIGN.fullmatch(saved_call):
                callsign = saved_call
        except (OSError, UnicodeError):
            pass
        base = pathlib.Path(__file__).resolve().parent
        self.geo_tools = runpy.run_path(str(base / "FT8-geografia.py"))
        self.geography = self.geo_tools["Geography"](base / "FT8-geografia.zip", "")
        self.flags = {code: flag_png(flag) for code, flag in self.geography.flags.items()}
        self.locator = ""
        try:
            saved = self.locator_file.read_text(encoding="ascii").strip()
            self.geography.set_locator(saved)
            self.locator = saved
        except (OSError, ValueError):
            pass
        self.baud = 19200
        try:
            saved_baud = int(baud_file.read_text(encoding="ascii"))
            if saved_baud in CIV_BAUD_RATES:
                self.baud = saved_baud
        except (OSError, ValueError):
            pass
        self.serial = threading.Lock()
        self.dx_cluster = Cluster(config_path=baud_file.with_name("dx-cluster.json"))
        self.rbn = RbnBandmap(self.geography.entity)
        self.official_rbn = OfficialRbn(self.geography.entity)
        self.rbn_reports = ic7300_rbn.Reports(
            self.official_rbn, self.geography, self.flags,
            ic7300_rbn.PersonalHistory(pathlib.Path.home() / ".local/state/dye-rbn/mine.json"))
        self.official_rbn.on_report = lambda row: self.rbn_reports.history.append(
            row, (self.state.get("callsign") or "").upper())
        self.lock = threading.Lock()
        self.transmitter = ic7300_ft8_tx.Transmitter(self, tx_enabled)
        self.msk_tx = ic7300_msk_tx.Controller(self)
        self.ft8_auto = ic7300_ft8_auto.Controller(self)
        self.cw_directory = ic7300_qrz_xml.Directory()
        self.eqsl = ic7300_eqsl.Service(baud_file.with_name("eqsl.json"), self.ft8_log_contents)
        self.marconi = ic7300_marconi.Roster(baud_file.with_name("marconi-members.json"))
        threading.Thread(target=self.marconi.run, daemon=True).start()
        self.eqsl_inbox=ic7300_eqsl_inbox.Inbox(self.eqsl)
        threading.Thread(target=self.eqsl.run,daemon=True).start()
        self.js8_tx = ic7300_js8_tx.Controller(self)
        self.ft8_recent_tx = collections.deque(maxlen=32)
        self.ft8_recent_rx = collections.deque(maxlen=96)
        self.ft8_cq_grids = collections.OrderedDict()
        self.ft8_rx_completed = collections.deque(maxlen=16)
        self.ft8_preview = None
        self.ft8_band_activity = collections.deque(maxlen=12)
        self.ft8_selected_peer = None
        self.pending = queue.Queue(maxsize=3)
        self.history = collections.deque(maxlen=32)
        self.spectrum_pcm = b""
        self.spectrum_sequence = 0
        self.audio_ready = threading.Condition()
        self.audio_chunks = collections.deque(maxlen=25)
        self.audio_sequence = 0
        self.cw_ai = ic7300_deepcw.NeuralCW(self, cw_parse_calls)
        self.audio_clients = threading.BoundedSemaphore(4)
        self.rf_sampled_at = -float("inf")
        self.rf_scope = {"sequence": 0, "frame": None, "status": "Attesa dati CI-V"}
        self.capture_slot = ""
        self.capture_elapsed = 0.0
        self.trv = None
        self.ft8 = False
        self.sstv_png = b""
        self.digital_mode = None
        self.ft8_generation = 0
        self.sstv_mode_file = baud_file.with_name("sstv-last-mode")
        try:
            last_sstv_mode = self.sstv_mode_file.read_text(encoding="ascii").strip()
        except OSError:
            last_sstv_mode = ""
        if last_sstv_mode not in SSTV_RX_MODES[1:]:
            last_sstv_mode = ""
        self.antenna_swr_file = baud_file.with_name("antenna-swr.json")
        try:
            last_swr = json.loads(self.antenna_swr_file.read_text())
            if (not isinstance(last_swr, dict) or type(last_swr.get("hz")) is not int
                    or type(last_swr.get("high")) is not bool
                    or not isinstance(last_swr.get("last"), str)):
                last_swr = None
        except (OSError, ValueError):
            last_swr = None
        self.antenna_compare = None
        self.js8_chat_file = baud_file.with_name("js8-chat.json")
        self.state = dict(controllerStandby=False, js8Chat=ic7300_js8.load_chat(self.js8_chat_file), antennaOn=None, antennaBaseline=None, antennaComparing=False, antennaMeasuring=False, antennaSwr=last_swr, sstvLastMode=last_sstv_mode, hz=None, rfHz=None, rfPower=None, dataMod=None, transmitting=False, mode=None, filterHz=None, strength=None, ft8=False, rx={}, baud=self.baud, ntp=False, ntpServer="", radio="Lettura CI-V", slot=None, decoding=None, locator=self.locator, callsign=callsign, messages=[],
                          seconds=0, missed=0, audio="Attesa audio", cwText="", cwRawText="", cwRecognizedCalls=[], cwWpm=None, cwSkimmer=False, cwSkimmerRows=[], cwSkimmerTones=[None,None], cwPitchHz=600, cwAfc=True, cwAfcStatus="AFC SW · attesa nota", cwAfcTone=None, cwAfcDecodeHz=None, cwAfcVfoHz=None, wsprProfile="Fast", js8Speed="Normal", js8CqOnly=False, js8TxBusy=False,
                          cwSkimmerChannel=0, cwSkimmerRevision=0, cwSkimmerHeld=[], cwClearRevision=0, cwAfcRevision=0,
                          cwAi=False, cwAiRevision=0, cwAiStatus="off", cwAiMs=None, cwAiDropped=0, cwAiBlocks=0,
                          js8TxRfAvailable=self.js8_tx.rf_available, js8TxStatus="",
                          rttyText="", rttyAfc=True, rttyOffsetHz=0, rttyProfile="AUTO",
                          rttyBaud=None, rttyShift=170, digitalMode=None,
                          sstv=False, sstvMode="", sstvLines=0, sstvTotal=0, sstvSeq=0,
                          sstvPartial=False, sstvRxMode="Auto", sstvSyncRequest=0,
                          sstvImmediate=False, sstvSynced=False, sstvFinished=False)
        self.single_afc = ic7300_cw_afc.SingleAFC()
        self.single_afc.reset(self.state)
        self.marine = ic7300_marine.Marine(self)
        self.marine.resume()

    def remember_sstv_mode(self, mode):
        if mode != self.state["sstvLastMode"]:
            self.state["sstvLastMode"] = mode
            try:
                self.sstv_mode_file.write_text(mode, encoding="ascii")
            except OSError as exc:
                print(f"Memoria formato SSTV: {exc}", flush=True)

    def update(self, **fields):
        with self.lock:
            previous_mode = self.state.get("mode")
            if fields.get("mode") in RTTY_MODES and previous_mode is not None and previous_mode not in RTTY_MODES:
                fields.update(rttyAfc=True, rttyOffsetHz=0)
            self.state.update(fields)

    def set_callsign(self, value):
        if not isinstance(value, str):
            raise ValueError("Nominativo non valido.")
        callsign = value.strip().upper()
        if callsign and not CALLSIGN.fullmatch(callsign):
            raise ValueError("Nominativo non valido.")
        with self.lock:
            self.callsign_file.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.callsign_file.with_suffix(".tmp")
            temporary.write_text(callsign + "\n", encoding="ascii")
            temporary.replace(self.callsign_file)
            self.state["callsign"] = callsign
        return callsign

    def record_completed_tx(self, slot, hz, text, tone=None):
        with self.lock:
            self.ft8_recent_tx.append({"slot": slot, "hz": hz, "text": text, "tone": tone})

    def remember_ft8_cq_grid(self, slot, band, message):
        if not band or not message.startswith("CQ "):
            return
        call, grid = self.geo_tools["sender_and_grid"](message)
        if not grid:
            return
        key = (band, call)
        previous = self.ft8_cq_grids.get(key)
        if previous is not None and previous[0] > slot:
            return
        self.ft8_cq_grids[key] = (slot, grid)
        self.ft8_cq_grids.move_to_end(key)
        if len(self.ft8_cq_grids) > 4096:
            self.ft8_cq_grids.popitem(last=False)

    def save_ft8_qso(self, data):
        with self.lock:
            proof = None
            if data.get("auto") is True:
                slot = data.get("txSlot")
                if type(slot) is not int:
                    raise ValueError("Slot TX non valido per il log automatico.")
                proof = next((tx for tx in self.ft8_recent_tx if tx["slot"] == slot and tx["hz"] == data.get("hz")), None)
                words = proof["text"].split() if proof else []
                to, sender, report = (word.strip("<>") for word in words) if len(words) == 3 else ("", "", "")
                if (not proof or to != data.get("call") or sender != self.state["callsign"]
                        or not re.fullmatch(r"R?[+-][0-9]{2}", report) or not data.get("received")):
                    raise ValueError("Serve un rapporto trasmesso e un rapporto ricevuto per il log automatico.")
                if proof.get("logged"):
                    return "QSO già presente nel log."
                data = {**data, "sent": report.removeprefix("R")}
                if not ic7300_adif.text(data, "grid"):
                    key = (ic7300_adif.band_for_hz(data.get("hz")), to)
                    cq = self.ft8_cq_grids.get(key)
                    if cq:
                        data["grid"] = cq[1]
            record = ic7300_adif.qso_record(data, self.state["callsign"], self.locator)
            existing = self.ft8_log_contents()
            if record in existing:
                if proof:
                    proof["logged"] = True
                return "QSO già presente nel log."
            self.adif_file.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.adif_file.with_suffix(".tmp")
            temporary.write_bytes(existing + record)
            temporary.replace(self.adif_file)
            if proof:
                proof["logged"] = True
        return "QSO salvato nel log ADIF."

    def ft8_log_contents(self):
        try:
            return self.adif_file.read_bytes()
        except FileNotFoundError:
            return ic7300_adif.HEADER

    def set_digital_mode(self, mode, reset=False):
        with self.lock:
            if self.digital_mode == mode and not reset:
                return
            self.digital_mode = mode
            self.ft8_preview = None
            self.ft8 = mode == "FT8"
            self.ft8_generation += 1
            self.capture_slot = ""
            self.capture_elapsed = 0.0
            self.state.update(ft8=self.ft8, digitalMode=mode, slot=None, decoding=None, messages=[], seconds=0, missed=0,
                              mskStatus="", js8Rows=[], js8Status="", aprsRows=[], aprsStatus="")

    def digital_session(self):
        with self.lock:
            return self.digital_mode, self.ft8_generation

    def js8_session(self):
        with self.lock:
            if (self.digital_mode == "JS8" and self.state["mode"] == "PKTUSB"
                    and not self.state["transmitting"] and self.state["hz"] is not None):
                return self.ft8_generation, self.state["rfHz"] or self.state["hz"], self.state["js8Speed"]
        return None

    def append_js8_chat_locked(self, row):
        chat = (self.state["js8Chat"] + [row])[-ic7300_js8.CHAT_LIMIT:]
        ic7300_js8.store_chat(self.js8_chat_file, chat)
        self.state["js8Chat"] = chat

    def simulate_js8_reply(self, call, text):
        with self.lock:
            if self.digital_mode != "JS8" or self.state["transmitting"]:
                raise ValueError("La simulazione richiede JS8Call in RX")
            if call != "@APRSIS" and not any(row["direction"] == "RX" and row["call"] == call
                                               for row in self.state["js8Chat"]):
                raise ValueError("Seleziona un nominativo ricevuto")
            row = ic7300_js8.simulation(call, text, self.state.get("callsign"), self.state["hz"])
            self.append_js8_chat_locked(row)
        print(f"JS8 chat simulata · {row['call']} · {row['utc']} UTC", flush=True)
        return row

    def js8_results(self, stream, session):
        for line in stream:
            row = ic7300_js8.parse_line(line)
            if row is None:
                continue
            with self.lock:
                if (self.digital_mode != "JS8" or self.ft8_generation != session[0]
                        or self.state["transmitting"] or self.state["js8Speed"] != session[2]):
                    continue
                rows = self.state["js8Rows"]
                self.state["js8Rows"] = (rows + [row])[-60:]
                if ic7300_js8.PEER.fullmatch(row["call"]):
                    try:
                        self.append_js8_chat_locked(dict(row, direction="RX", hz=session[1],
                                                         date=time.strftime("%Y-%m-%d", time.gmtime())))
                    except OSError as error:
                        print(f"Storico JS8Call: {error}", flush=True)
            print(f"JS8 {row['speed']} {session[1]} Hz · {row['utc']} UTC · {row['db']} dB · "
                  f"{row['tone']} Hz · {row['call']} · {row['message']}", flush=True)

    def decode_js8_stream(self):
        engine = pathlib.Path.home() / ".local/bin/ic7300-js8-rx"
        def command(session):
            return [str(engine), "--stdin", "--rate", str(RATE), "--frequency",
                    str(session[1]), "--depth", "1", "--submode", ic7300_js8.SPEEDS[session[2]][0]]
        self.decode_audio_stream("JS8", self.js8_session, self.js8_results, command,
                                 "js8Status", lambda session: f"Ricezione attiva · USB-D · {session[2]}")

    def aprs_session(self):
        with self.lock:
            if (self.digital_mode == "APRS" and self.state["mode"] == "PKTUSB"
                    and self.state["hz"] is not None and not self.state["transmitting"]):
                return self.ft8_generation, self.state["hz"]
            return None

    def aprs_results(self, stream, session):
        for line in stream:
            packet = ic7300_aprs.parse(line)
            if packet:
                with self.lock:
                    if (self.digital_mode == "APRS" and self.state["mode"] == "PKTUSB"
                            and not self.state["transmitting"]
                            and (self.ft8_generation, self.state["hz"]) == session):
                        self.state["aprsRows"] = (self.state.get("aprsRows", []) + [packet])[-80:]

    def decode_aprs_stream(self):
        self.decode_audio_stream("APRS", self.aprs_session, self.aprs_results,
                                 lambda _: ic7300_aprs.command(RATE), "aprsStatus",
                                 lambda _: "Ricezione attiva · USB-D · AFSK 300 baud",
                                 ic7300_aprs.CONFIG)

    def decode_audio_stream(self, protocol, get_session, receive, command, status_key, ready, config=None):
        with tempfile.TemporaryDirectory(prefix=f"ic7300-{protocol.lower()}-") as directory:
            if config:
                (pathlib.Path(directory) / "aprs.conf").write_text(config)
            while True:
                session = get_session()
                if session is None:
                    time.sleep(.2)
                    continue
                try:
                    with subprocess.Popen(
                        command(session),
                        cwd=directory, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        bufsize=0,
                    ) as decoder:
                        reader = threading.Thread(target=receive,
                            args=(io.TextIOWrapper(decoder.stdout, encoding="utf-8", errors="replace"), session),
                            daemon=True)
                        reader.start()
                        try:
                            self.update(**{status_key: ready(session)})
                            with self.audio_ready:
                                sequence = self.audio_sequence
                            while get_session() == session and decoder.poll() is None:
                                with self.audio_ready:
                                    self.audio_ready.wait_for(lambda: self.audio_sequence > sequence, timeout=.2)
                                    available = [(n, chunk) for n, chunk in self.audio_chunks if n > sequence]
                                if get_session() != session or not available:
                                    continue
                                if available[0][0] != sequence + 1:
                                    raise RuntimeError(f"Audio {protocol} discontinuo")
                                for _, chunk in available:
                                    if not select.select([], [decoder.stdin], [], .2)[1]:
                                        raise RuntimeError(f"Decoder {protocol} in ritardo")
                                    if os.write(decoder.stdin.fileno(), chunk) != len(chunk):
                                        raise RuntimeError(f"Flusso {protocol} incompleto")
                                sequence = available[-1][0]
                            if get_session() == session:
                                raise RuntimeError(f"Decoder {protocol} interrotto")
                        finally:
                            if decoder.poll() is None:
                                decoder.kill()
                            decoder.wait()
                            reader.join()
                except (OSError, RuntimeError) as error:
                    self.update(**{status_key: str(error)})
                    time.sleep(2)

    def msk_session(self):
        with self.lock:
            if self.digital_mode == "MSK144" and self.state["mode"] == "PKTUSB" and not self.state["transmitting"]:
                return self.ft8_generation
            return None

    def msk_results(self, stream, token):
        for line in stream:
            match = MSK144_DECODE.fullmatch(line.strip("\x00\r\n "))
            if match is None:
                continue
            utc, snr, _, frequency, message = match.groups()
            message = message.strip()
            now = dt.datetime.now(dt.timezone.utc)
            stamp = now.replace(hour=int(utc[:2]), minute=int(utc[2:4]), second=int(utc[4:]), microsecond=0)
            slot = slot_label(stamp.timestamp() // 15 * 15)
            # The stream decoder supplies zero for WAV-relative DT.
            row = (snr, "—", frequency, message)
            with self.lock:
                if self.ft8_generation != token or self.state["transmitting"]:
                    continue
                self.msk_tx.receive(stamp, snr, message, token)
                rows = self.state["messages"] if self.state["slot"] == slot else []
                index = next((i for i, existing in enumerate(rows) if existing[3] == message), len(rows))
                if index >= 64 or (index < len(rows) and int(rows[index][0]) >= int(snr)):
                    continue
                updated = rows.copy()
                updated[index:index+1] = self.geography_rows([row])
                self.state.update(slot=slot, messages=updated)
                print(f"MSK144 {utc} UTC {snr} dB {frequency} Hz {message}", flush=True)

    def decode_msk_stream(self):
        with tempfile.TemporaryDirectory(prefix="ic7300-msk-") as directory:
            while True:
                token = self.msk_session()
                if token is None:
                    time.sleep(.2)
                    continue
                try:
                    with subprocess.Popen(
                        [str(MSK144_WORKER), "--depth=1", "--rxfreq=1500",
                         "--spot-reporter-enable=false", "--file-log-enable=false"],
                        cwd=directory, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, bufsize=0,
                    ) as decoder:
                        reader = threading.Thread(target=self.msk_results,
                                                  args=(io.TextIOWrapper(decoder.stdout, encoding="ascii", errors="replace"), token),
                                                  daemon=True)
                        reader.start()
                        try:
                            self.update(mskStatus="Ricezione attiva · 1500 Hz")
                            with self.audio_ready:
                                sequence = self.audio_sequence
                            while self.msk_session() == token and decoder.poll() is None:
                                with self.audio_ready:
                                    self.audio_ready.wait_for(lambda: self.audio_sequence > sequence, timeout=.2)
                                    available = [(number, chunk) for number, chunk in self.audio_chunks if number > sequence]
                                if self.msk_session() != token or not available:
                                    continue
                                if available[0][0] != sequence + 1:
                                    raise RuntimeError("Audio MSK144 discontinuo")
                                data = b"".join(chunk for _, chunk in available)
                                if not select.select([], [decoder.stdin], [], .2)[1]:
                                    raise RuntimeError("Decoder MSK144 in ritardo")
                                if os.write(decoder.stdin.fileno(), data) != len(data):
                                    raise RuntimeError("Flusso MSK144 incompleto")
                                sequence = available[-1][0]
                            if decoder.poll() is not None and self.msk_session() == token:
                                raise RuntimeError("Decoder MSK144 interrotto")
                        finally:
                            decoder.kill()
                            decoder.wait()
                            reader.join()
                except (OSError, RuntimeError) as error:
                    self.update(mskStatus=str(error))
                    time.sleep(1)

    def station_country(self, call):
        label, code = self.geography.country(call)
        # Preserve the operating entity on CW cards while using Italy's flag.
        country = "Sicily" if label == b"Sicily" else self.geography.country_names.get(code)
        if not country and label != b"---":
            country = label.decode()
        return country, code, self.flags.get(code)

    def qso_geography(self, record):
        country, _, flag = self.station_country(record["CALL"].upper())
        origin = record.get("MY_GRIDSQUARE", "").upper()
        grid = record.get("GRIDSQUARE", "").upper()
        km = None
        if ic7300_adif.GRID.fullmatch(origin) and ic7300_adif.GRID.fullmatch(grid):
            center = self.geo_tools["locator_center"](origin[:6])
            km = self.geo_tools["distance_km"](center, grid[:6])
        return country, flag, km

    def geography_rows(self, rows):
        result = []
        for row in rows:
            if self.digital_mode == "WSPR":
                fields = row[3].partition(" · ")[0].split()
                call = fields[0].strip("<>")
                grid = fields[1] if len(fields) == 4 and self.geo_tools["GRID"].fullmatch(fields[1]) else None
            else:
                call, grid = self.geo_tools["sender_and_grid"](row[3])
            country, code, flag = self.station_country(call)
            distance = (self.geo_tools["distance_km"](self.geography.origin, grid)
                        if self.geography.origin and grid else None)
            result.append((*row[:4], country, code, flag, distance))
        return result

    def set_locator(self, locator):
        if locator and not self.geo_tools["GRID"].fullmatch(locator):
            raise ValueError("Locator non valido. Usa 4 o 6 caratteri, per esempio JN45AC.")
        with self.lock:
            self.locator_file.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.locator_file.with_suffix(".tmp")
            temporary.write_text(locator + "\n", encoding="ascii")
            temporary.replace(self.locator_file)
            self.geography.set_locator(locator)
            self.locator = locator
            self.state.update(locator=locator, messages=self.geography_rows(self.state["messages"]))
        return f"Locator {locator} salvato." if locator else "Locator rimosso."

    def rig(self, *commands):
        return subprocess.run(
            ["rigctl", "-m", "3073", "-r", self.port, "-s", str(self.baud), *commands],
            check=True, capture_output=True, text=True, timeout=5,
        ).stdout.strip()

    def read_frequency(self):
        hz = int(self.rig("f").splitlines()[-1])
        self.publish_frequency(hz)
        return hz

    def publish_frequency(self, hz):
        if self.trv is not None and not TRV_IF <= hz <= 29_700_000:
            self.trv = None
        rf = None if self.trv is None else self.trv * 1_000_000 + hz - TRV_IF
        if self.digital_mode in ("WSPR", "MSK144", "JS8", "APRS") and (hz != self.state["hz"] or rf != self.state["rfHz"]):
            self.set_digital_mode(self.digital_mode, reset=True)
        with self.lock:
            self.state.update(hz=hz, rfHz=rf, radio=f"CI-V · {self.baud} baud", baud=self.baud)
            self.single_afc.sync(self.state)
        return rf

    def civ_link(self):
        import serial
        link = serial.Serial(baudrate=self.baud, timeout=.08, write_timeout=.5)
        link.port = self.port
        link.dtr = False
        link.rts = False
        return link

    @staticmethod
    def civ_request(link, command, value=None, *, timeout=1.0):
        link.reset_input_buffer()
        link.write(b"\xfe\xfe\x94\xe0" + command + (value or b"") + b"\xfd")
        deadline = time.monotonic() + timeout
        buffer = bytearray()
        while time.monotonic() < deadline:
            buffer.extend(link.read_until(b"\xfd"))
            if not buffer.endswith(b"\xfd"):
                continue
            frame = bytes(buffer).lstrip(b"\xfe")
            buffer.clear()
            if frame == b"\xe0\x94\xfa\xfd":
                raise ValueError(f"Comando CI-V {command.hex()} rifiutato")
            if value is not None and frame == b"\xe0\x94\xfb\xfd":
                return b""
            if value is None and frame.startswith(b"\xe0\x94" + command):
                return frame[2 + len(command):-1]
        raise ValueError(f"Nessuna risposta CI-V al comando {command.hex()}")

    def civ_frequency(self, link, *, timeout=1.0):
        frequency = self.civ_request(link, b"\x03", timeout=timeout)
        if len(frequency) != 5:
            raise ValueError("Risposta VFO CI-V incompleta")
        return int(frequency[::-1].hex())

    @staticmethod
    def read_scope_frame(link):
        prefix = b"\xe0\x94\x27\x00\x00"
        deadline = time.monotonic() + .95
        metadata = None
        levels = bytearray()
        expected = 0
        pending = bytearray()
        while time.monotonic() < deadline:
            pending.extend(link.read_until(b"\xfd"))
            if not pending.endswith(b"\xfd"):
                continue
            packet = bytes(pending).lstrip(b"\xfe")
            pending.clear()
            if not (packet.startswith(prefix) or packet.startswith(b"\x00" + prefix[1:])):
                continue
            part = packet[len(prefix):-1]
            if len(part) < 2 or part[1] != 0x11:
                continue
            division = part[0]
            if division == 1:
                levels.clear()
                expected = 2
                metadata = part[2:] if len(part) == 14 else None
                if metadata is not None and metadata[-1] != 0:
                    raise ValueError("Panorama RF fuori scala sulla radio")
            elif metadata is not None and division == expected:
                levels.extend(part[2:])
                expected = 0x10 if division == 9 else division + 1
                if division != 0x11:
                    continue
                if len(levels) != 475 or max(levels) > 160:
                    raise ValueError("Frame RF incompleto o non valido")
                mode = metadata[0]
                first = int(metadata[1:6][::-1].hex())
                second = int(metadata[6:11][::-1].hex())
                low, high = (first-second, first+second) if mode == 0 else (first, second)
                if mode > 3 or not 0 <= low < high:
                    raise ValueError("Scala RF CI-V non valida")
                return {"low": low, "high": high, "levels": list(levels)}
            else:
                metadata = None
        raise ValueError("Nessun frame RF. Controlla SCOPE e la velocità CI-V USB.")

    def rf_snapshot(self):
        """One frame per visible client request, with no pending work after it returns."""
        with self.lock:
            age = time.monotonic() - self.rf_sampled_at
            if age < .8:
                return self.rf_scope.copy()
            # Share frames across web and touch. Never queue a request behind the VFO.
            if not self.serial.acquire(blocking=False):
                if age < 2:
                    return self.rf_scope.copy()
                return {**self.rf_scope, "frame": None, "status": "Attesa dati CI-V"}
        try:
            try:
                with self.civ_link() as link:
                    if self.civ_request(link, b"\x27\x10") != b"\x01":
                        raise ValueError("Apri MENU → SCOPE sulla radio.")
                    active = self.civ_request(link, b"\x27\x11")
                    if active not in (b"\x00", b"\x01"):
                        raise ValueError("Stato dell’uscita RF CI-V non riconosciuto")
                    if active == b"\x00":
                        self.civ_request(link, b"\x27\x11", b"\x01")
                    try:
                        frame = self.read_scope_frame(link)
                    finally:
                        if active == b"\x00":
                            self.civ_request(link, b"\x27\x11", b"\x00")
                status = f"CI-V USB · {len(frame['levels'])} punti"
            except (OSError, ValueError) as error:
                frame, status = None, str(error)
            with self.lock:
                self.rf_sampled_at = time.monotonic()
                self.rf_scope = {"sequence": self.rf_scope["sequence"] + int(frame is not None),
                                 "frame": frame, "status": status}
                return self.rf_scope.copy()
        finally:
            self.serial.release()

    def read_data_tx_passband(self, link):
        raw = self.civ_request(link, ic7300_ft8_tx.DATA_TBW, timeout=.35)
        if len(raw) != 1 or raw[0] >> 4 > 3 or raw[0] & 15 > 3:
            raise ValueError("Risposta CI-V TBW USB-D non valida.")
        low = (100, 200, 300, 500)[raw[0] & 15]
        high = (2500, 2700, 2800, 2900)[raw[0] >> 4]
        passband = (low, high)
        self.update(ft8TxPassband=passband, ft8TxToneLimits=ic7300_ft8_tx.tone_limits(passband))
        return passband

    def civ_filter_width(self, link, mode_code):
        if mode_code == 5:  # FM uses fixed passbands.
            return None
        data = self.civ_request(link, b"\x1a\x03")
        if len(data) != 1:
            raise ValueError("Risposta larghezza filtro CI-V incompleta")
        index = int(data.hex())
        if mode_code == 2:
            return (index + 1) * 200
        return (index + 1) * 50 if index < 10 else (index - 4) * 100

    def set_baud(self, baud):
        with self.serial:
            previous = self.baud
            self.baud = baud
            try:
                raw = self.rig("f").splitlines()
                hz = int(raw[-1])
                if not 30_000 <= hz <= 74_800_000:
                    raise ValueError("Risposta VFO fuori intervallo")
                self.baud_file.parent.mkdir(parents=True, exist_ok=True)
                temporary = self.baud_file.with_suffix(".tmp")
                temporary.write_text(f"{baud}\n", encoding="ascii")
                temporary.replace(self.baud_file)
            except (OSError, ValueError, IndexError, subprocess.SubprocessError) as error:
                self.baud = previous
                raise ValueError(f"Prova a {baud} baud fallita. Velocità mantenuta: {previous} baud.") from error
            self.update(baud=baud, radio=f"CI-V · {baud} baud")
            return f"{baud} baud salvati. VFO letto a {hz / 1e6:.6f} MHz."

    def ntp_status(self):
        try:
            synchronized = subprocess.check_output(
                ["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
                text=True, timeout=3,
            ).strip() == "yes"
            server = subprocess.check_output(
                ["timedatectl", "show-timesync", "-p", "ServerName", "--value"],
                text=True, timeout=3,
            ).strip()
        except (OSError, subprocess.SubprocessError):
            synchronized, server = False, ""
        self.update(ntp=synchronized, ntpServer=server)
        return synchronized

    def poll_clock(self):
        boot_synced = False
        last_error = None
        while True:
            ntp_ready = self.ntp_status()
            with self.lock:
                receiving = self.state["hz"] is not None and not self.state["transmitting"]
            if not boot_synced and ntp_ready and receiving and not self.transmitter.lock.locked():
                try:
                    message = self.sync_radio_clock()
                except (OSError, ValueError) as error:
                    if str(error) != last_error:
                        last_error = str(error)
                        print(f"Orologio al boot · {last_error}", flush=True)
                else:
                    boot_synced = True
                    print(f"Orologio al boot · {message}", flush=True)
            time.sleep(30 if boot_synced else 5)

    def sync_radio_clock(self):
        import serial

        if not self.ntp_status():
            raise ValueError("Il controller è ancora in attesa di sincronizzazione NTP.")
        link = serial.Serial(baudrate=self.baud, timeout=.2, write_timeout=1)
        link.port = self.port
        link.dtr = False
        link.rts = False
        with self.serial, link:
            if self.civ_request(link, ic7300_ft8_tx.PTT) != b"\x00":
                raise ValueError("Orologio CI-V: radio in trasmissione o stato RX non confermato.")

            def clock_command(register, value=None):
                command = bytes((0x1a, 0x05, 0x00, register))
                link.reset_input_buffer()
                link.write(b"\xfe\xfe\x94\xe0" + command + (value or b"") + b"\xfd")
                deadline = time.monotonic() + 2
                buffer = bytearray()
                while time.monotonic() < deadline:
                    buffer.extend(link.read_until(b"\xfd"))
                    if not buffer.endswith(b"\xfd"):
                        continue
                    frame = bytes(buffer).lstrip(b"\xfe")
                    buffer.clear()
                    if frame == b"\xe0\x94\xfa\xfd":
                        raise ValueError(f"Orologio CI-V: comando {register:02X} rifiutato.")
                    if value is not None and frame == b"\xe0\x94\xfb\xfd":
                        return b""
                    if value is None and frame.startswith(b"\xe0\x94" + command):
                        return frame[2 + len(command):-1]
                raise ValueError(f"Orologio CI-V: nessuna risposta al comando {register:02X}.")

            offset = clock_command(0x96)
            if len(offset) != 3 or offset[2] not in (0, 1):
                raise ValueError("Offset UTC della radio illeggibile.")
            hours, minutes = (int(byte.hex()) for byte in (offset[:1], offset[1:2]))
            shift = dt.timedelta(hours=hours, minutes=minutes) * (-1 if offset[2] else 1)
            zone = dt.timezone(shift)
            now = dt.datetime.now(zone)
            clock_command(0x94, bytes.fromhex(now.strftime("%Y%m%d")))
            clock_command(0x95, bytes.fromhex(now.strftime("%H%M")))
            date = clock_command(0x94).hex()
            clock = clock_command(0x95).hex()
            confirmed = dt.datetime.strptime(date + clock, "%Y%m%d%H%M").replace(tzinfo=zone)
            if abs((dt.datetime.now(zone) - confirmed).total_seconds()) >= 120:
                raise ValueError("La radio ha restituito una data o un’ora diversa da quella inviata.")
            return f"Radio aggiornata: {confirmed:%d/%m/%Y %H:%M} (UTC{confirmed:%z})."

    def rf_power_limit(self):
        if self.digital_mode == "MSK144" and self.trv is None:
            return ic7300_msk_tx.TX_POWER_MAX
        return TRV_POWER_MAX if self.trv is not None else FT8_POWER_MAX if self.ft8 else 255

    def read_rf_power(self, link):
        data = self.civ_request(link, RF_POWER)
        if len(data) != 2 or not data.hex().isdigit() or int(data.hex()) > 255:
            raise ValueError("Risposta Potenza RF CI-V non valida")
        raw = int(data.hex())
        self.update(rfPower=round(raw * 100 / 255))
        return raw

    def write_rf_power(self, link, raw):
        if self.civ_request(link, ic7300_ft8_tx.PTT) != b"\x00":
            raise ValueError("Regola la potenza RF in ricezione.")
        self.civ_request(link, RF_POWER, bytes.fromhex(f"{raw:04d}"))
        actual = self.read_rf_power(link)
        if actual != raw:
            raise ValueError("La radio non ha confermato la potenza richiesta.")
        return round(actual * 100 / 255)

    def enforce_rf_power(self, link, limit):
        if self.read_rf_power(link) > limit:
            self.write_rf_power(link, limit)

    def set_rf_power(self, percent):
        with self.serial, self.civ_link() as link:
            return self.write_rf_power(link, min(round(percent * 255 / 100), self.rf_power_limit()))

    def read_data_mod(self, link):
        data = self.civ_request(link, ic7300_ft8_tx.DATA_MOD)
        if len(data) != 1 or data[0] not in DATA_MOD_SOURCES:
            raise ValueError("Sorgente DATA MOD non riconosciuta.")
        name = DATA_MOD_SOURCES[data[0]]
        self.update(dataMod=name)
        return data[0]

    def set_data_mod(self, source):
        if self.transmitter.lock.locked():
            raise ValueError("Annulla lo slot FT8 prima di cambiare DATA MOD.")
        with self.serial, self.civ_link() as link:
            if self.civ_request(link, ic7300_ft8_tx.PTT) != b"\x00":
                raise ValueError("Cambia DATA MOD solo in ricezione.")
            if self.read_data_mod(link) != source:
                self.civ_request(link, ic7300_ft8_tx.DATA_MOD, bytes((source,)))
                if self.read_data_mod(link) != source:
                    raise ValueError("La radio non ha confermato DATA MOD.")
            return DATA_MOD_SOURCES[source]

    @staticmethod
    def civ_mode(selected):
        """Decode command 26 00 for the selected VFO, using rigctl mode names."""
        if len(selected) != 3 or selected[1] not in (0, 1) or selected[2] not in (1, 2, 3):
            raise ValueError("Modo o filtro CI-V non valido")
        code, data, number = selected
        modes = {0: "LSB", 1: "USB", 2: "AM", 3: "CW", 4: "RTTY", 5: "FM", 7: "CWR", 8: "RTTYR"}
        if code not in modes:
            raise ValueError("Modo CI-V sconosciuto")
        mode = modes[code]
        if data:
            mode = {0: "PKTLSB", 1: "PKTUSB", 2: "AM-D", 5: "FM-D"}.get(code, mode)
        # Match the existing display defaults if the variable-width query fails.
        width = (15000, 10000, 7000)[number-1] if code == 5 else (
            6000 if code == 2 else 2400 if code in (0, 1) else 500)
        return mode, width

    @staticmethod
    def civ_strength(raw):
        """Convert IC-7300 S-meter BCD to dB relative to S9 (Hamlib IC7300_STR_CAL)."""
        if len(raw) != 2 or not raw.hex().isdecimal() or int(raw.hex()) > 255:
            raise ValueError("Risposta S-meter CI-V non valida")
        level = int(raw.hex())
        curve = ((0, -54), (10, -48), (30, -36), (60, -24), (90, -12), (120, 0), (241, 64))
        for (lo, start), (hi, stop) in zip(curve, curve[1:]):
            if level <= hi:
                return start + round((level - lo) * (stop - start) / (hi - lo))
        return curve[-1][1]

    def civ_rx_status(self, link):
        """Read front-panel values on the same connection without a rigctl startup probe."""
        strength = self.civ_strength(self.civ_request(link, b"\x15\x02", timeout=.35))
        rx = {}
        for name, command, choices in (
                ("ATT", b"\x11", {0: 0, 0x20: 20}),
                ("PREAMP", b"\x16\x02", {0: 0, 1: 1, 2: 2}),
                ("NB", b"\x16\x22", {0: 0, 1: 1}),
                ("NR", b"\x16\x40", {0: 0, 1: 1})):
            raw = self.civ_request(link, command, timeout=.35)
            if len(raw) != 1 or raw[0] not in choices:
                raise ValueError(f"Risposta {name} CI-V non valida")
            rx[name] = choices[raw[0]]
        return strength, rx

    def poll(self):
        telemetry_at = 0.0
        while True:
            comparing = self.antenna_compare is not None
            try:
                with self.serial:
                    with self.civ_link() as link:
                        dial_hz = self.civ_frequency(link)
                        self.publish_frequency(dial_hz)
                        tx = None
                        try:
                            tx = self.civ_request(link, ic7300_ft8_tx.PTT)
                            if tx in (b"\x00", b"\x01"):
                                self.update(transmitting=tx == b"\x01")
                        except ValueError:
                            pass
                        if comparing:
                            self.poll_antenna_compare(link, dial_hz, tx)
                        if not comparing and time.monotonic() >= telemetry_at:
                            if tx == b"\x00":
                                try:
                                    tuner_state = self.civ_request(link, bytes.fromhex("1c01"), timeout=.35)
                                    self.update(antennaOn=tuner_state == b"\x01" if tuner_state in (b"\x00", b"\x01") else None)
                                except ValueError:
                                    self.update(antennaOn=None)
                            try:
                                self.read_data_mod(link)
                            except ValueError:
                                self.update(dataMod=None)
                            selected = self.civ_request(link, b"\x26\x00")
                            if selected and selected[0] in (3, 7) and tx == b"\x00":
                                try:
                                    setting = self.civ_request(link, bytes.fromhex("1a050053"), timeout=.35)
                                    if setting not in (b"\x00", b"\x01"):
                                        raise ValueError("Lato CW non valido")
                                    normal = "USB" if setting == b"\x01" else "LSB"
                                    side = "USB" if (normal == "USB") != (selected[0] == 7) else "LSB"
                                    self.update(cwNormalSide=normal, cwSide=side)
                                except ValueError:
                                    self.update(cwNormalSide=None, cwSide=None)
                            elif selected and selected[0] not in (3, 7):
                                self.update(cwSide=None)
                            if selected[:2] == b"\x01\x01" and tx == b"\x00":
                                try:
                                    self.read_data_tx_passband(link)
                                except ValueError:
                                    self.update(ft8TxPassband=None, ft8TxToneLimits=None)
                            try:
                                limit = self.rf_power_limit()
                                raw = self.read_rf_power(link)
                                if (raw > limit and (self.trv is not None or selected[:2] == b"\x01\x01")
                                        and self.civ_request(link, ic7300_ft8_tx.PTT) == b"\x00"):
                                    self.write_rf_power(link, limit)
                            except ValueError:
                                self.update(rfPower=None)
                            mode, width = self.civ_mode(selected)
                            try:
                                width = self.civ_filter_width(link, selected[0]) or width
                            except ValueError:
                                pass
                            # Do not open rigctl on each refresh. Even for a read it probes
                            # the other VFO (25 01) while the operator is using the MHz menu.
                            try:
                                strength, rx = self.civ_rx_status(link)
                            except ValueError:
                                strength, rx = None, {}
                            if mode != "PKTUSB" and not (self.digital_mode == "RPR" and mode == "USB"):
                                self.set_digital_mode(None)
                            self.update(mode=mode, filter=selected[2], filterHz=width, strength=strength,
                                        rx=rx, ft8=self.ft8)
                            telemetry_at = time.monotonic() + 2
            except (OSError, ValueError, IndexError, subprocess.SubprocessError) as error:
                self.update(mode=None, filterHz=None, rfPower=None, radio=f"CI-V: {error}")
            time.sleep(.07 if comparing else .35)

    @staticmethod
    def tuner_swr(raw):
        if len(raw) != 2 or not raw.hex().isdecimal():
            return None
        level = int(raw.hex())
        if level > 255:
            return None
        if level > 120:
            return ">3,0:1"
        for low, high, start, end in ((0, 48, 1.0, 1.5), (48, 80, 1.5, 2.0), (80, 120, 2.0, 3.0)):
            if level <= high:
                value = start + (level - low) * (end - start) / (high - low)
                return f"{value:.2f}".replace(".", ",") + ":1"

    def read_powered_swr(self, link):
        power = self.civ_request(link, bytes.fromhex("1511"), timeout=.35)
        if len(power) != 2 or not power.hex().isdecimal() or not 0 < int(power.hex()) <= 255:
            return b""
        return self.civ_request(link, bytes.fromhex("1512"), timeout=.35)

    def arm_antenna_compare(self):
        with self.serial, self.civ_link() as link:
            if (self.trv is not None or self.transmitter.lock.locked()
                    or self.civ_request(link, ic7300_ft8_tx.PTT) != bytes(1)
                    or self.civ_request(link, bytes.fromhex("1c01")) != bytes(1)):
                raise ValueError("Avvia il confronto in RX, con accordatore disinserito e fuori TRV.")
            self.antenna_compare = dict(hz=self.civ_frequency(link), deadline=time.monotonic()+45, sample=None)
            message = "Confronto in ascolto per 45 s. Leggi lo SWR sulla radio durante la stessa portante."
            self.antenna_swr_file.unlink(missing_ok=True)
            self.update(antennaComparing=True, antennaBaseline=None, antennaSwr=None, antennaResult=message)
            return message

    def poll_antenna_compare(self, link, dial_hz, tx):
        session = self.antenna_compare
        if session is None:
            return
        if dial_hz != session["hz"] or time.monotonic() >= session["deadline"] or (tx == bytes(1) and session["sample"]):
            self.antenna_compare = None
            sample = session["sample"] if dial_hz == session["hz"] else None
            if sample:
                message = f"SWR Prima acquisito: {sample['value']} · CI-V {sample['raw']} · Po {sample['po']}"
                print(f"{dial_hz} Hz · {message}", flush=True)
            else:
                message = "Confronto concluso senza una lettura SWR valida."
            self.update(antennaComparing=False, antennaBaseline=sample, antennaResult=message)
            return
        if tx != bytes([1]):
            return
        try:
            if self.civ_request(link, bytes.fromhex("1c01"), timeout=.35) != bytes(1):
                return
            po = self.civ_request(link, bytes.fromhex("1511"), timeout=.35)
            if len(po) != 2 or not po.hex().isdecimal() or not 0 < int(po.hex()) <= 255:
                return
            raw = self.civ_request(link, bytes.fromhex("1512"), timeout=.35)
            value = self.tuner_swr(raw)
            if value is not None and self.civ_request(link, ic7300_ft8_tx.PTT, timeout=.35) == bytes([1]):
                session["sample"] = dict(hz=dial_hz, value=value, raw=raw.hex(), po=po.hex())
                self.update(antennaBaseline=session["sample"])
        except ValueError:
            pass

    def measure_antenna_baseline(self):
        if not self.transmitter.lock.acquire(blocking=False):
            raise ValueError("TX digitale in corso o programmato.")
        ptt = ic7300_ft8_tx.PTT
        mode_cmd = bytes.fromhex("2600")
        try:
            with self.serial, self.civ_link() as link:
                if self.trv is not None or self.msk_tx.running or self.civ_request(link, ptt) != bytes(1):
                    raise ValueError("Misura disponibile in RX e fuori TRV.")
                if self.civ_request(link, bytes.fromhex("1c01")) != bytes(1):
                    raise ValueError("Disinserisci l’accordatore prima di misurare lo SWR.")
                hz = self.civ_frequency(link)
                mode = self.civ_request(link, mode_cmd)
                if len(mode) != 3:
                    raise ValueError("Modo e filtro CI-V non confermati.")
                power = self.read_rf_power(link)
                sample = None
                keyed = False
                self.antenna_swr_file.unlink(missing_ok=True)
                self.update(antennaBaseline=None, antennaSwr=None, antennaMeasuring=True)
                try:
                    carrier_mode = bytes.fromhex("040001")
                    self.civ_request(link, mode_cmd, carrier_mode)
                    if self.civ_request(link, mode_cmd) != carrier_mode:
                        raise ValueError("Modo RTTY per la portante non confermato.")
                    if self.read_rf_power(link) != power:
                        self.write_rf_power(link, power)
                    keyed = True
                    self.civ_request(link, ptt, bytes([1]), timeout=.35)
                    deadline = time.monotonic() + 3
                    while time.monotonic() < deadline:
                        if self.civ_request(link, ptt, timeout=.25) == bytes([1]):
                            raw = self.read_powered_swr(link)
                            value = self.tuner_swr(raw)
                            if value is not None and self.civ_request(link, ptt, timeout=.25) == bytes([1]):
                                sample = dict(hz=hz,value=value,raw=raw.hex(),power=round(power*100/255))
                                self.update(antennaBaseline=sample)
                        time.sleep(.06)
                finally:
                    if keyed:
                        for _ in range(3):
                            try:
                                self.civ_request(link, ptt, bytes(1), timeout=.35)
                                if self.civ_request(link, ptt, timeout=.35) == bytes(1):
                                    break
                            except (OSError,ValueError):
                                continue
                        else:
                            raise ValueError("Ritorno in RX non confermato. Controlla la radio.")
                    try:
                        self.civ_request(link, mode_cmd, mode)
                        if self.civ_request(link, mode_cmd) != mode:
                            raise ValueError("Ripristino del modo e del filtro non confermato.")
                    finally:
                        if self.read_rf_power(link) != power:
                            self.write_rf_power(link, power)
                if sample is None:
                    raise ValueError("SWR Prima non acquisito: nessuna portante valida rilevata.")
                message = f"SWR Prima acquisito: {sample['value']} · CI-V {sample['raw']} · RX"
                print(f"{hz} Hz · RTTY · potenza RF {sample['power']}% · {message}",flush=True)
                self.update(antennaBaseline=sample, antennaResult=message)
                return message
        finally:
            self.update(antennaMeasuring=False)
            self.transmitter.lock.release()

    def start_antenna_tuner(self, *, toggle=False, disable=False):
        if not self.transmitter.lock.acquire(blocking=False):
            raise ValueError("TX digitale in corso o programmato.")
        try:
            with self.serial, self.civ_link() as link:
                if self.trv is not None or self.msk_tx.running:
                    raise ValueError("Accordatura disponibile in RX e fuori TRV.")
                if self.civ_request(link, bytes.fromhex("1c00")) != b"\x00":
                    raise ValueError("La radio deve essere in RX.")
                tuner = bytes.fromhex("1c01")
                current = self.civ_request(link, tuner)
                if current not in (b"\x00", b"\x01"):
                    raise ValueError("Accordatore già in uso o stato sconosciuto.")
                if disable and current == b"\x00":
                    self.update(antennaOn=False)
                    return "Accordatore già disinserito"
                if toggle or disable:
                    desired = b"\x00" if current == b"\x01" else b"\x01"
                    try:
                        self.civ_request(link, tuner, desired)
                    except ValueError as error:
                        if str(error) != "Comando CI-V 1c01 rifiutato":
                            raise
                        if desired == b"\x01":
                            raise ValueError("Inserimento diretto rifiutato dalla radio. Usa Avvia accordatura.") from error
                        raise ValueError("Disinserimento rifiutato dalla radio.") from error
                    if self.civ_request(link,tuner) != desired:
                        raise ValueError("Stato accordatore non confermato.")
                    self.update(antennaOn=desired == b"\x01")
                    return "Accordatore inserito" if desired == b"\x01" else "Accordatore disinserito"
                dial_hz = self.civ_frequency(link)
                self.civ_request(link, tuner, b"\x02")
                started = time.monotonic()
                deadline = started + 14
                saw_tx = False
                swr = None
                baseline = self.state.get("antennaBaseline") or {}
                before = baseline.get("value") if baseline.get("hz") == dial_hz else None
                high_swr = False
                tx_status = bytes.fromhex("1c00")
                while time.monotonic() < deadline:
                    ptt = self.civ_request(link, tx_status)
                    if ptt == b"\x01":
                        saw_tx = True
                        try:
                            raw = self.read_powered_swr(link)
                        except ValueError:
                            raw = b""
                        if self.civ_request(link, tx_status) == b"\x01":
                            sample = self.tuner_swr(raw)
                            if sample is not None:
                                swr = sample
                                high_swr = int(raw.hex()) > 48
                    else:
                        current = self.civ_request(link, tuner)
                        if (current in (b"\x00", b"\x01") and ptt == b"\x00"
                                and (saw_tx or time.monotonic() - started >= .8)):
                            self.update(antennaOn=current == b"\x01")
                            if swr is not None:
                                reading = dict(hz=dial_hz, before=before, last=swr, high=high_swr)
                                self.update(antennaSwr=reading)
                                try:
                                    temporary = self.antenna_swr_file.with_suffix(".tmp")
                                    temporary.parent.mkdir(parents=True, exist_ok=True)
                                    temporary.write_text(json.dumps(reading))
                                    temporary.replace(self.antenna_swr_file)
                                except OSError as error:
                                    print(f"Salvataggio SWR: {error}", flush=True)
                            status = ("Accordatore inserito" if current == b"\x01" else
                                      "Accordatura non riuscita · accordatore disinserito")
                            reading = f"SWR durante TUNE {swr}" if swr else "SWR non rilevato"
                            return f"{status} · RX · {reading}"
                    time.sleep(.15)
                raise ValueError("Esito dell’accordatura non confermato. Controlla la radio.")
        finally:
            self.transmitter.lock.release()

    def tune(self, hz, usb, trv, digital=None, receive_only=False):
        with self.serial:
            if receive_only and (self.trv is not None or self.rig("t").strip() != "0"):
                raise ValueError("Sintonia disponibile in RX e fuori da TRV")
            if trv is not None:
                with self.civ_link() as link:
                    self.enforce_rf_power(link, TRV_POWER_MAX)
            self.rig("F", str(hz))
            actual = self.read_frequency()
            if actual != hz:
                raise ValueError(f"VFO letto: {actual} Hz. Richiesti: {hz} Hz.")
            if digital or usb:
                mode = digital or "FT8"
                if mode == "SSB":
                    mode = "LSB" if actual < 10_000_000 else "USB"
                self.set_mode_locked(mode)
            self.trv = trv
            self.update(rfHz=None if trv is None else trv * 1_000_000)
            return actual

    def rbn_cw_peak(self, pitch=None, filter_hz=None):
        # A CW character may contain silence. Collect independent short
        # windows and require a recurrent narrow peak, ignoring silent ones.
        samples = bytearray()
        with self.audio_ready:
            sequence = self.audio_sequence
        deadline = time.monotonic() + 2.0
        while len(samples) < RATE * 2 * 1.5 and time.monotonic() < deadline:
            with self.audio_ready:
                self.audio_ready.wait_for(lambda: self.audio_sequence > sequence, timeout=.2)
                for number, chunk in self.audio_chunks:
                    if number > sequence:
                        samples.extend(chunk)
                sequence = self.audio_sequence
        return self.rbn_cw_peak_samples(np.frombuffer(samples, dtype="<i2"), pitch, filter_hz)

    @staticmethod
    def rbn_cw_peak_samples(samples, pitch=None, filter_hz=None):
        width = int(RATE * .12)
        freq = np.fft.rfftfreq(8192, 1/RATE)
        # RBN uses its fixed search interval. For software AFC, cover the
        # receiver filter, including tones more than 160 Hz from the sidetone.
        radius = min(450, max(160, (filter_hz or 500) // 2))
        low, high = (350, 850) if pitch is None else (max(150, pitch-radius), pitch+radius)
        band = np.flatnonzero((freq >= low) & (freq <= high))
        window = np.hanning(width)
        estimates = []
        for offset in range(0, len(samples)-width+1, width//2):
            segment = samples[offset:offset+width].astype(float)
            power = np.abs(np.fft.rfft(segment * window, n=8192))
            peak = int(band[np.argmax(power[band])])
            floor = max(float(np.median(power[band])), 1.0)
            if pitch is not None:
                # The highest bin inside a clipped window can be the slope of
                # an out-of-band signal. Check both sides in the original FFT.
                if power[peak] <= max(power[peak-1], power[peak+1]):
                    continue
                if power[peak] < max(power[peak-10], power[peak+10]) * 1.5:
                    continue
                nearby = np.r_[power[peak-72:peak-20], power[peak+21:peak+73]]
                floor = max(floor, float(np.median(nearby)))
            if power[peak] >= floor * 5 and power[peak] >= 100:
                estimates.append(float(freq[peak]))
        if len(estimates) < 3:
            return None
        best = max(estimates, key=lambda x: sum(abs(x-y) <= 12 for y in estimates))
        group = [x for x in estimates if abs(x-best) <= 12]
        if len(group) < 3 or len(group) < len(estimates)*.55:
            return None
        return round(float(np.median(group)))

    def center_rbn_cw(self, nominal):
        self.update(cwPitchHz=600)
        try:
            with self.serial, self.civ_link() as link:
                setting = self.civ_request(link, bytes.fromhex("1a050053"), timeout=.35)
                selected = self.civ_request(link, b"\x26\x00")
                if setting not in (b"\x00", b"\x01") or not selected or selected[0] not in (3, 7):
                    raise ValueError("Lato CW non disponibile")
                side = "USB" if (setting == b"\x01") != (selected[0] == 7) else "LSB"
            self.update(cwSide=side)
            time.sleep(.25)
            before = self.rbn_cw_peak()
            if before is None:
                return nominal, "CW 600 Hz: segnale non identificato"
            target = nominal + (before - 600) * (1 if side == "USB" else -1)
            if abs(target - nominal) <= 5:
                return nominal, f"CW centrata: {before} Hz"
            with self.serial:
                if self.rig("t").strip() != "0" or self.read_frequency() != nominal:
                    return self.state["hz"], "CW: sintonia modificata durante la misura"
                self.rig("F", str(target))
                actual = self.read_frequency()
            time.sleep(.2)
            after = self.rbn_cw_peak()
            result = (f"CW centrata: {before} → {after} Hz" if after is not None and abs(after - 600) <= 15
                      else f"CW corretta da {before} Hz; conferma tono in attesa")
            print(f"RBN CW: nominal={nominal} actual={actual} before={before} after={after} side={side}", flush=True)
            return actual, result
        except (ValueError, OSError, RuntimeError) as error:
            return self.state["hz"], f"CW: {error}"

    def step(self, delta):
        with self.serial, self.civ_link() as link:
            target = self.civ_frequency(link) + delta
            if not 30_000 <= target <= 74_800_000:
                raise ValueError("Frequenza fuori intervallo")
            self.civ_request(link, b"\x05", bytes.fromhex(f"{target:010d}")[::-1])
            actual = self.civ_frequency(link)
            rf = self.publish_frequency(actual)
            if actual != target:
                raise ValueError(f"VFO letto: {actual} Hz. Richiesti: {target} Hz.")
            return actual, rf

    def set_filter(self, number):
        with self.serial:
            with self.civ_link() as link:
                command = b"\x26\x00"
                current = self.civ_request(link, command)
                if len(current) != 3:
                    raise ValueError("Risposta filtro CI-V incompleta")
                self.civ_request(link, command, current[:2] + bytes((number,)))
                if self.civ_request(link, command) != current[:2] + bytes((number,)):
                    raise ValueError("La radio non ha confermato il filtro richiesto")
                try:
                    direct_width = self.civ_filter_width(link, current[0])
                except ValueError:
                    direct_width = None
            mode, width = self.rig("m").splitlines()
            actual_width = direct_width if direct_width is not None else int(width)
            self.update(filter=number, mode=mode, filterHz=actual_width)
            return f"FIL{number} confermato · {actual_width} Hz"

    def set_mode_locked(self, mode):
        requested = "PKTUSB" if mode in (*SLOT_SECONDS, "JS8", "APRS") else mode
        if mode == "RPR":
            requested = "USB"
        if mode == "SSTV":
            requested = "LSB" if (self.state["hz"] or 14230000) < 10000000 else "USB"
        passband = "3000" if mode in ("SSTV", "MSK144", "JS8", "APRS", "RPR") else "2400" if mode in (*SLOT_SECONDS, "PKTUSB") else "10000" if mode == "FM" else "0"
        if mode == "FT8":
            with self.civ_link() as link:
                self.enforce_rf_power(link, TRV_POWER_MAX if self.trv is not None else FT8_POWER_MAX)
        self.rig("M", requested, passband)
        actual, width = self.rig("m").splitlines()
        if actual != requested:
            raise ValueError(f"Modo letto: {actual}. Richiesto: {requested}.")
        self.set_digital_mode(mode if mode in (*SLOT_SECONDS, "JS8", "APRS", "RPR") else None)
        with self.lock:
            if actual in RTTY_MODES and self.state.get("mode") not in RTTY_MODES:
                self.state.update(rttyAfc=True, rttyOffsetHz=0)
            self.state.update(mode=actual, filterHz=int(width), sstv=mode == "SSTV", cwSide=None)
        if mode in ("SSTV", "RPR"):
            return f"{mode} RX · {actual}"
        return f"{mode} RX · radio in USB-D" if mode in (*SLOT_SECONDS, "JS8", "APRS") else f"Modo confermato: {actual}"

    def set_mode(self, mode):
        with self.serial:
            if mode in ("CW", "CWR"):
                if self.transmitter.lock.locked() or self.state.get("mskTxBusy"):
                    raise ValueError("Cambio modo sospeso durante la sequenza TX.")
                with self.civ_link() as link:
                    if self.civ_request(link, ic7300_ft8_tx.PTT) != b"\x00":
                        raise ValueError("Cambio modo CW disponibile solo in RX.")
            if mode == "SSB":
                mode = "LSB" if (self.state["hz"] or 14074000) < 10000000 else "USB"
            return self.set_mode_locked(mode)

    def read_rx(self):
        controls = ("ATT", "PREAMP", "NB", "NR")
        values = self.rig("l", "ATT", "l", "PREAMP", "u", "NB", "u", "NR").splitlines()
        if len(values) != len(controls):
            raise ValueError("Risposta controlli RX incompleta")
        state = dict(zip(controls, map(int, values)))
        self.update(rx=state)
        return state

    def toggle_rx(self, control):
        with self.serial:
            current = self.read_rx()[control]
            if control == "PREAMP":
                value = (current + 1) % 3
                command = "L"
            elif control == "ATT":
                value = 0 if current else 20
                command = "L"
            else:
                value = 0 if current else 1
                command = "U"
            self.rig(command, control, str(value))
            actual = self.read_rx()[control]
            if actual != value:
                raise ValueError(f"{control}: valore effettivo {actual}, richiesto {value}.")
            return f"{control}: {actual}" if actual else f"{control} disattivato"

    def sstv_eqsl_ocr(self,png,session):
        try:
            result=subprocess.run(["tesseract","stdin","stdout","--psm","11"],input=png,capture_output=True,timeout=12,check=True)
            text=result.stdout.decode(errors="replace")
            with self.lock:
                if self.state.get("sstv") and self.state.get("hz")==session[1] and self.state.get("sstvSyncRequest")==session[3] and self.sstv_png==png:
                    self.state["sstvOcrText"]=text
        except (OSError,subprocess.SubprocessError):pass

    def clear_cw(self):
        """Invalidate both in-flight decoders without changing the radio or marker selection."""
        with self.lock:
            s = self.state
            if s.get("mode") not in ("CW", "CWR") or s.get("transmitting") is not False:
                raise ValueError("CLR disponibile solo in ricezione CW")
            rows = [dict(row, text="", transcript="", rawText="", calls=[], call="", contacts=None)
                    for row in s.get("cwSkimmerRows", [])]
            s.update(cwClearRevision=s.get("cwClearRevision", 0) + 1,
                     cwText="", cwRawText="", cwRecognizedCalls=[], cwContacts=None,
                     cwSkimmerRows=rows, cwSkimmerHeld=[])
            if s.get("cwAi"):
                self.cw_ai.reset()

    def cw_skimmer_loop(self):
        """Decode the shared receive stream independently of the USB capture loop."""
        sequence = 0
        session = None
        skimmer = None
        paused = False
        clear_revision = 0
        while True:
            with self.audio_ready:
                self.audio_ready.wait_for(lambda: self.audio_sequence > sequence, timeout=.2)
                chunks = [(number, chunk) for number, chunk in self.audio_chunks if number > sequence]
                latest = self.audio_sequence
            with self.lock:
                state = self.state.copy()
            active = (state.get("mode"), state.get("hz"), state.get("filterHz"), state.get("cwPitchHz"), tuple(state.get("cwSkimmerTones", ())), state.get("cwSkimmerRevision"))
            discontinuity = bool(chunks and chunks[0][0] != sequence + 1)
            sequence = latest
            if clear_revision != state.get("cwClearRevision", 0):
                clear_revision = state["cwClearRevision"]
                if skimmer:
                    skimmer.clear_text()
                # The queued blocks may predate the button press.
                continue
            if not (state.get("cwSkimmer") and state.get("transmitting") is False and active[0] in ("CW", "CWR")):
                if active[0] not in (None, "CW", "CWR"):
                    skimmer = session = None
                if not paused:
                    self.update(cwSkimmerRows=[], cwSkimmerHeld=[])
                paused = True
                continue
            afc = bool(state.get("cwAfc"))
            if active != session or discontinuity or paused:
                old = skimmer
                skimmer = CWSkimmer(active[3] or 600, active[2], active[4])
                if old:
                    skimmer.resume(old, session[1], active[1], state.get("cwSide"))
                    if afc and active[0] == session[0] and active[4:] == session[4:]:
                        skimmer.follow_tuning(session[1], active[1], state.get("cwSide"), old.shift)
                session = active
                paused = False
            if chunks:
                own = state.get("callsign", "")
                rows = skimmer.feed(b"".join(chunk for _, chunk in chunks), own, afc)
                held = skimmer.held_rows(rows, own)
                with self.lock:
                    current = self.state
                    if (current.get("cwSkimmer") and current.get("transmitting") is False and
                            current.get("cwClearRevision", 0) == clear_revision and
                            (current.get("mode"), current.get("hz"), current.get("filterHz"), current.get("cwPitchHz"), tuple(current.get("cwSkimmerTones", ())), current.get("cwSkimmerRevision")) == active):
                        current.update(cwSkimmerRows=rows, cwSkimmerHeld=held)

    def capture_slots(self):
        while True:
            capture = None
            try:
                slot = (time.time() // 7.5 + 1) * 7.5
                time.sleep(max(0, slot - time.time()))
                capture = subprocess.Popen(
                    ["arecord", "-q", "-D", self.device, "-f", "S16_LE", "-r",
                     str(RATE), "-c", "1", "--buffer-time=80000", "--period-time=20000", "-t", "raw"],
                    stdout=subprocess.PIPE,
                )
                with self.lock:
                    self.single_afc.discard()
                self.update(audio="Ricezione attiva")
                visual = bytearray()
                cw_decoder = CWDecoder()
                cw_session = None
                cw_revision = 0
                rtty_decoder = None
                rtty_session = None
                sstv_decoder = None
                sstv_session = None
                sstv_snapshot = None
                sstv_publish_at = 0.0
                while True:
                    pcm = bytearray()
                    stamp = slot_label(slot)
                    protocol, token = self.digital_session()
                    if protocol not in SLOT_SECONDS or slot % SLOT_SECONDS[protocol]:
                        protocol = None
                    period = SLOT_SECONDS.get(protocol, 7.5)
                    frame = int(RATE * period) * 2
                    base_frame = int(RATE * SLOT_SECONDS["FT4"] * 2)
                    with self.lock:
                        dial = self.state["rfHz"] or self.state["hz"]
                    early_ft8 = False
                    changed = False
                    while len(pcm) < frame:
                        size = min(LIVE_AUDIO_BYTES, frame - len(pcm), base_frame - len(pcm) % base_frame)
                        chunk = capture.stdout.read(size)
                        if len(chunk) != size:
                            raise RuntimeError("Acquisizione USB interrotta")
                        pcm.extend(chunk)
                        with self.audio_ready:
                            self.audio_sequence += 1
                            self.audio_chunks.append((self.audio_sequence, chunk))
                            self.audio_ready.notify_all()
                        visual.extend(chunk)
                        with self.lock:
                            mode, hz = self.state["mode"], self.state["hz"]
                            cw_pitch = self.state["cwPitchHz"]
                            cw_own = self.state.get("callsign", "")
                            # Both decoders use the very same audio position and lock.
                            self.single_afc.feed(self.state, chunk)
                            if self.state.get("cwAi"):
                                self.cw_ai.feed(chunk)
                            cw_afc = self.state.get("cwAfc")
                            revision = self.state.get("cwClearRevision", 0)
                            cw_decode_pitch = cw_pitch
                            if cw_afc and self.state.get("cwAfcVfoHz") == hz:
                                cw_decode_pitch = self.state.get("cwAfcDecodeHz") or cw_pitch
                            rtty_afc = self.state["rttyAfc"]
                            rtty_profile = self.state["rttyProfile"]
                            sstv_active = self.state["sstv"] and mode in ("USB", "LSB") and not self.state["transmitting"]
                            sstv_rx = self.state["sstvRxMode"]
                            sstv_request = self.state["sstvSyncRequest"]
                            sstv_immediate = self.state["sstvImmediate"]
                            if protocol and token == self.ft8_generation:
                                self.capture_slot = stamp
                                self.capture_elapsed = len(pcm) / (RATE * 2)
                            if len(visual) >= SPECTRUM_BYTES:
                                self.spectrum_pcm = bytes(visual[:SPECTRUM_BYTES])
                                self.spectrum_sequence += 1
                                del visual[:SPECTRUM_HOP_BYTES]
                        session = (mode, hz, cw_pitch) if mode in ("CW", "CWR") else None
                        if revision != cw_revision:
                            cw_decoder.clear_text()
                            cw_revision = revision
                        # A single failed CI-V poll is not a switch out of CW.
                        if mode is not None and session != cw_session:
                            tracking = bool(session and cw_session and cw_afc and
                                            session[0]==cw_session[0] and session[2]==cw_session[2] and
                                            abs((session[1] or 0)-(cw_session[1] or 0))<=45)
                            if not tracking:
                                cw_decoder = CWDecoder(cw_decode_pitch, cw_decoder.text if session else "")
                            if session is None:
                                self.update(cwText="", cwRawText="", cwRecognizedCalls=[], cwWpm=None)
                            cw_session = session
                        if session is not None:
                            if cw_decoder.pitch != cw_decode_pitch:
                                cw_decoder.set_pitch(cw_decode_pitch)
                            raw = cw_decoder.feed(chunk)
                            text, calls = cw_decoder.readout(cw_own)
                            with self.lock:
                                if self.state.get("cwClearRevision", 0) == cw_revision:
                                    self.state.update(cwText=text, cwRawText=raw[-180:],
                                                      cwRecognizedCalls=calls, cwWpm=cw_decoder.wpm)
                        session = (mode, hz, rtty_afc, rtty_profile) if mode in RTTY_MODES else None
                        if session != rtty_session:
                            rtty_decoder = RTTYDecoder(reverse=mode == "RTTYR", afc=rtty_afc, profile=rtty_profile) if session else None
                            rtty_session = session
                            self.update(rttyText="", rttyOffsetHz=0, rttyBaud=None, rttyShift=170)
                        if rtty_decoder is not None:
                            decoded = rtty_decoder.feed(chunk)
                            self.update(rttyText=decoded, rttyOffsetHz=rtty_decoder.offset,
                                        rttyBaud=rtty_decoder.baud if rtty_decoder.profile_ready else None,
                                        rttyShift=rtty_decoder.shift)
                        session = (mode, hz, sstv_rx, sstv_request) if sstv_active else None
                        if session != sstv_session:
                            sstv_session = session
                            sstv_snapshot = None
                            sstv_decoder = SSTVDecoder(sstv_rx, sstv_immediate) if session else None
                            with self.lock:
                                self.sstv_png = b""
                                self.state.update(sstvMode="",sstvLines=0,sstvTotal=0,sstvPartial=False,
                                                  sstvFinished=False,sstvSynced=False,sstvRecovering=False,sstvOcrText="",sstvSeq=self.state["sstvSeq"]+1)
                                if not self.state["sstv"]:
                                    self.state["sstvImmediate"] = False
                        if sstv_decoder is not None:
                            sstv_decoder.feed(chunk)
                            progress = (sstv_decoder.mode,sstv_decoder.lines,sstv_decoder.total,sstv_decoder.finished, bool(sstv_decoder.missed_sync))
                            now = time.monotonic()
                            if progress != sstv_snapshot and (now >= sstv_publish_at or progress[3]):
                                sstv_snapshot = progress
                                sstv_publish_at = now+.6
                                png = sstv_decoder.png()
                                partial = sstv_decoder.partial
                                synced = bool(progress[0]) and (not sstv_decoder.immediate or sstv_decoder.confirmed_syncs >= 4)
                                if png and progress[3] and progress[1] >= 4 and synced:
                                    try:
                                        save_sstv_image(png, session[1], progress[0] + (" Parziale" if partial else ""))
                                        threading.Thread(target=self.sstv_eqsl_ocr,args=(png,session),daemon=True).start()
                                    except OSError as exc:
                                        print(f"Archivio SSTV: {exc}", flush=True)
                                with self.lock:
                                    self.sstv_png = png
                                    self.state.update(sstvMode=progress[0],sstvLines=progress[1],
                                                      sstvTotal=progress[2],sstvPartial=partial,
                                                      sstvFinished=progress[3],sstvSynced=synced,
                                                      sstvSeq=self.state["sstvSeq"]+1,
                                                      sstvRecovering=progress[4] and not progress[3])
                                    if synced and progress[1]:
                                        self.remember_sstv_mode(progress[0])
                                    if progress[3] and self.state["sstvSyncRequest"] == sstv_request:
                                        self.state["sstvImmediate"] = False
                        if protocol == "FT8" and not early_ft8 and len(pcm) >= RATE * 27:
                            early_ft8 = True
                            lag = time.time() - (slot + len(pcm) / (RATE * 2))
                            if lag > .55 or lag < -.25:
                                print(f"FT8 acquisizione {stamp} UTC: fase {lag:+.3f} s", flush=True)
                                raise RuntimeError("Acquisizione FT8 fuori fase · riallineamento UTC")
                            self.update(ft8AudioLag=round(lag, 3))
                            with self.lock:
                                receiving = token == self.ft8_generation and not self.state["transmitting"]
                            if receiving:
                                try:
                                    samples = bytes(pcm).ljust(frame, b"\0")
                                    self.pending.put_nowait((slot, samples, protocol, token, dial))
                                    threading.Thread(target=self.decode_ft8_preview,
                                                     args=(samples, slot, token), daemon=True).start()
                                except queue.Full:
                                    with self.lock:
                                        self.state["missed"] += 1
                        if protocol == "WSPR" and len(pcm) % base_frame == 0:
                            with self.lock:
                                changed = token != self.ft8_generation or dial != (self.state["rfHz"] or self.state["hz"])
                                if changed:
                                    self.capture_slot = ""
                                    self.capture_elapsed = 0.0
                            if changed:
                                break
                    # Restart capture on the UTC grid if its sample clock has fallen behind.
                    if protocol in SLOT_SECONDS and len(pcm) == frame and time.time() - (slot + period) > 1.5:
                        raise RuntimeError("Acquisizione USB fuori fase · riallineamento agli slot UTC")
                    if (protocol and protocol not in ("MSK144", "FT8") and len(pcm) == frame and (protocol, token) == self.digital_session()
                            and (protocol != "WSPR" or dial is not None and not changed)):
                        try:
                            self.pending.put_nowait((slot, bytes(pcm), protocol, token, dial))
                        except queue.Full:
                            with self.lock:
                                self.state["missed"] += 1
                    slot += len(pcm) / (RATE * 2)
            except (OSError, RuntimeError) as error:
                self.update(audio=str(error), cwText="", cwRawText="", cwRecognizedCalls=[], cwWpm=None, cwSkimmerRows=[], rttyText="", rttyOffsetHz=0)
                with self.audio_ready:
                    self.audio_chunks.clear()
                with self.lock:
                    self.capture_slot = ""
                    self.capture_elapsed = 0.0
                    self.spectrum_pcm = b""
                time.sleep(2)
            finally:
                if capture is not None:
                    capture.terminate()
                    capture.wait()
                    capture.stdout.close()

    def ft8_hash_peer(self, slot, dial):
        with self.lock:
            selected = self.ft8_selected_peer
            if self.transmitter.lock.locked():
                recent = next((entry for entry in reversed(self.ft8_recent_tx)
                               if entry["hz"] == dial and 0 < slot - entry["slot"] <= 120), None)
                if recent:
                    target = recent["text"].split()[0].strip("<>")
                    if target != "CQ":
                        return target
            if selected and selected[1] == dial and time.monotonic() < selected[2]:
                return selected[0]
            return None

    def decode_ft8_preview(self, samples, slot, token):
        if not FT8_PREVIEW_ENGINE.is_file():
            return
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav") as temp:
                with wave.open(temp.name, "wb") as file:
                    file.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
                    file.writeframes(samples)
                trial = subprocess.run([str(FT8_PREVIEW_ENGINE), temp.name], stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, text=True, timeout=2, check=True)
        except (OSError, subprocess.SubprocessError):
            return
        messages = []
        for line in trial.stdout.splitlines():
            prefix, sep, message = line.partition(" ~ ")
            if sep and prefix[:6].isdigit():
                message = message.strip()
                if message and not message.startswith("Error [") and message not in messages:
                    messages.append(message)
        if not messages:
            return
        with self.lock:
            if self.ft8_generation != token or self.state["transmitting"]:
                return
            self.ft8_preview = (slot, json.dumps([slot_label(slot), messages[:12]], ensure_ascii=True))
        print(json.dumps(dict(mode="FT8 preview", utc=slot_label(slot), messages=len(messages),
                              after_slot_s=round(time.time()-slot, 3))), flush=True)

    def decode_ft8_live(self, command, directory, slot, token, start, dial, pcm):
        label = slot_label(slot)
        rows = []
        buffer = b""
        first_result = None
        timed_out = False
        peer = self.ft8_hash_peer(slot, dial)
        seed = ic7300_ft8_tx.hash_seed_file(directory, peer)
        warming_up = seed is not None
        if seed:
            command = [*command[:-1], str(seed), command[-1]]
        with tempfile.TemporaryFile() as errors, subprocess.Popen(
            command, cwd=directory, stdout=subprocess.PIPE, stderr=errors,
            env={**os.environ, "GFORTRAN_UNBUFFERED_PRECONNECTED": "1"},
        ) as decoder:
            try:
                while True:
                    if ("FT8", token) != self.digital_session():
                        return
                    remaining = FT8_DECODE_TIMEOUT - (time.monotonic() - start)
                    if remaining <= 0:
                        timed_out = True
                        break
                    if not select.select([decoder.stdout], [], [], min(.2, remaining))[0]:
                        continue
                    chunk = os.read(decoder.stdout.fileno(), 8192)
                    if not chunk and not buffer:
                        break
                    buffer += chunk or b"\n"
                    lines = buffer.split(b"\n")
                    buffer = lines.pop()
                    batch = []
                    for line in lines:
                        stripped = line.strip()
                        if warming_up:
                            if stripped.startswith(b"<DecodeFinished>"):
                                warming_up = False
                            continue
                        match = DECODE.match(stripped.decode("ascii", errors="replace"))
                        if match:
                            batch.append(match.groups())
                    if batch:
                        if first_result is None:
                            first_result = round(time.time() - slot, 3)
                        rows.extend(batch)
                        with self.lock:
                            if token == self.ft8_generation:
                                own = self.state.get("callsign")
                                band = ic7300_adif.band_for_hz(dial)
                                for row_db, _, row_tone, message in batch:
                                    self.remember_ft8_cq_grid(slot, band, message)
                                    self.ft8_auto.observe(slot,dial,row_db,row_tone,message)
                                    parts = message.split()
                                    if own and len(parts) == 3 and parts[0].strip("<>") == own:
                                        entry = {"slot": slot, "hz": dial, "text": message, "snr": row_db, "tone": int(row_tone)}
                                        if not any(item["slot"] == slot and item["hz"] == dial and
                                                   item["text"] == message for item in self.ft8_recent_rx):
                                            self.ft8_recent_rx.append(entry)
                                self.state.update(slot=label, messages=self.geography_rows(rows),
                                                  seconds=round(time.monotonic() - start, 3))
                    if not chunk:
                        break
            finally:
                if decoder.poll() is None:
                    try:
                        decoder.wait(timeout=.1)
                    except subprocess.TimeoutExpired:
                        decoder.kill()
                        decoder.wait()
        with self.lock:
            own_tx = any(entry["slot"] == slot and entry["hz"] == dial for entry in self.ft8_recent_tx)
        levels = None if own_tx else ic7300_ft8_tone.spectrum(pcm)
        finish = round(time.time() - slot, 3)
        seconds = round(time.monotonic() - start, 3)
        with self.lock:
            if token != self.ft8_generation:
                return
            self.state.update(slot=label, messages=self.geography_rows(rows), seconds=seconds)
            self.ft8_rx_completed.append((slot, dial))
            if levels is not None and dial:
                self.ft8_band_activity.append((slot, dial, levels, tuple(int(row[2]) for row in rows)))
            result = dict(mode="FT8", utc=dt.datetime.fromtimestamp(slot, dt.timezone.utc).isoformat(),
                          messages=len(rows), decode_s=seconds, first_result_s=first_result,
                          after_slot_s=finish, timed_out=timed_out)
            self.history.append(result)
        print(json.dumps(result), flush=True)

    def decode_slots(self):
        with tempfile.TemporaryDirectory(prefix="ic7300-rx-") as directory:
            while True:
                slot, pcm, protocol, token, dial = self.pending.get()
                if (protocol, token) != self.digital_session():
                    continue
                if protocol == "FT8" and time.time() - (slot + SLOT_SECONDS[protocol]) > FT8_DECODE_TIMEOUT:
                    with self.lock:
                        if token == self.ft8_generation:
                            self.state["missed"] += 1
                    continue
                stamp = dt.datetime.fromtimestamp(slot, dt.timezone.utc)
                path = pathlib.Path(directory) / stamp.strftime("%y%m%d_%H%M.wav" if protocol == "WSPR" else "%y%m%d_%H%M%S.wav")
                start = time.monotonic()
                self.update(decoding=slot_label(slot))
                try:
                    with wave.open(str(path), "wb") as file:
                        file.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
                        file.writeframes(pcm)
                    with self.lock:
                        profile = self.state["wsprProfile"]
                    wspr_options = ["-C", "3000"] if profile == "Fast" else []
                    command = (["wsprd", *wspr_options, "-f", f"{dial / 1e6:.6f}", str(path)] if protocol == "WSPR"
                               else [self.decoder, "--ft4" if protocol == "FT4" else "-8", str(path)])
                    if protocol == "FT8":
                        # jt9 is started for each slot; use FFTW's quick planning mode.
                        command = [self.decoder, "-8", "-p", "15", "-w", "0",
                                   "-L", "200", "-H", "3000", str(path)]
                        self.decode_ft8_live(command, directory, slot, token, start, dial, pcm)
                        continue
                    decode_limit = 105 if protocol == "WSPR" else 60
                    with subprocess.Popen(
                        command, cwd=directory,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                    ) as decoder:
                        while True:
                            try:
                                decoded, errors = decoder.communicate(timeout=.25)
                                break
                            except subprocess.TimeoutExpired:
                                if (protocol, token) != self.digital_session() or time.monotonic() - start > decode_limit:
                                    decoder.kill()
                                    decoded, errors = decoder.communicate()
                                    break
                        if (protocol, token) != self.digital_session():
                            continue
                        if decoder.returncode:
                            raise subprocess.CalledProcessError(decoder.returncode, decoder.args, decoded, errors)
                    rows = (list(decode_wspr_rows(decoded)) if protocol == "WSPR"
                            else [match.groups() for line in decoded.splitlines() if (match := DECODE.match(line.strip()))])
                    seconds = round(time.monotonic() - start, 3)
                    with self.lock:
                        if token != self.ft8_generation:
                            continue
                        self.state.update(slot=slot_label(slot), messages=self.geography_rows(rows),
                                          seconds=seconds)
                    result = dict(mode=protocol, utc=stamp.isoformat(), messages=len(rows), decode_s=seconds,
                                  after_slot_s=round(time.time() - slot, 3))
                    with self.lock:
                        if protocol == "WSPR":
                            result["profile"] = profile
                        self.history.append(result)
                    print(json.dumps(result), flush=True)
                except (OSError, subprocess.SubprocessError) as error:
                    if protocol=="WSPR":
                        try:
                            destination=self.baud_file.with_name("wspr-last-error.wav")
                            if path.exists():destination.write_bytes(path.read_bytes())
                            self.baud_file.with_name("wspr-last-error.txt").write_text(f"{stamp.isoformat()} {profile}: {error}\n{getattr(error,'stderr','') or ''}")
                        except OSError:pass
                        print(f"WSPR {stamp.isoformat()} {profile}: {error}",flush=True)
                    self.update(audio=f"Decodifica: {error}")
                finally:
                    with self.lock:
                        if self.ft8_preview and self.ft8_preview[0] == slot:
                            self.ft8_preview = None
                        self.state["decoding"] = None
                    path.unlink(missing_ok=True)


def save_sstv_image(png, hz, mode):
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    destination = SSTV_ARCHIVE / f"{stamp}-{hz}-{mode.replace(' ', '-')}.png"
    SSTV_ARCHIVE.mkdir(mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=SSTV_ARCHIVE, delete=False) as pending:
        temporary = pathlib.Path(pending.name)
        try:
            pending.write(png)
            pending.close()
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)


def sstv_archive_entries():
    entries = []
    for path in sorted(SSTV_ARCHIVE.glob("*.png"), reverse=True):
        if not SSTV_ARCHIVE_NAME.fullmatch(path.name):
            continue
        stamp, hz, mode = path.stem.split("-", 2)
        utc = dt.datetime.strptime(stamp, "%Y%m%dT%H%M%S.%fZ")
        caption = f"{utc:%d/%m/%Y · %H:%M:%S} UTC · {int(hz)/1e6:.6f} MHz · {mode.replace('-', ' ')}"
        url = f"/sstv-images/{path.name}"
        entries.append({"url": url, "caption": caption})
    return entries


def sstv_gallery():
    cards = []
    for entry in sstv_archive_entries():
        url, caption = entry["url"], entry["caption"]
        cards.append(f'<figure><a href="{url}"><img src="{url}" loading="lazy" alt="{caption}"></a><figcaption>{caption}</figcaption></figure>')
    images = "".join(cards) or "<p>Ancora nessuna immagine SSTV completa.</p>"
    return f"""<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rullino SSTV</title>
<style>
body{{background:#0b1520;color:#e8f4ff;font:1rem system-ui;margin:clamp(1rem,4vw,3rem)}}
a{{color:#8fdefd}} main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:1rem}}
figure{{margin:0;padding:1rem;background:#122536;border:1px solid #33586e;border-radius:.75rem}}
img{{display:block;width:100%;height:auto}} figcaption{{margin-top:.7rem}}
</style><a href="/">← Indietro al pannello</a><h1>Rullino SSTV</h1><main>{images}</main></html>""".encode()


class Handler(http.server.BaseHTTPRequestHandler):
    def send_data(self, status, content_type, payload, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        for key, value in headers:
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(payload)

    def send_json(self, status, data):
        self.send_data(status, "application/json; charset=utf-8", json.dumps(data).encode())

    def stream_audio(self):
        station = self.server.station
        if not station.audio_clients.acquire(blocking=False):
            self.send_error(503, "Audio RX busy")
            return
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.connection.settimeout(3)
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            with station.audio_ready:
                sequence = station.audio_sequence
            while True:
                with station.audio_ready:
                    if not station.audio_ready.wait_for(lambda: station.audio_sequence > sequence, timeout=20):
                        break
                    chunks = [chunk for number, chunk in station.audio_chunks if number > sequence]
                    sequence = station.audio_sequence
                if chunks:
                    self.wfile.write(b"".join(chunks))
        except OSError:
            pass
        finally:
            station.audio_clients.release()

    def do_GET(self):
        if self.path in ("/", "/IC-7300.html"):
            if self.server.server_address[0] == "10.42.0.1":
                print(f"Pannello hotspot da {self.client_address[0]}", flush=True)
            lang = current_language()
            page = PAGE.replace('<html lang="it">', f'<html lang="{lang}">', 1).replace('DYE-Controller V1.0', 'DYE-Controller V'+ic7300_updates.VERSION)
            page = page.replace("const uiLocale='it', uiLabels={};", browser_language_script(lang), 1)
            self.send_data(200, "text/html; charset=utf-8", page.encode())
        elif self.path == "/marine":
            from ic7300_marine_web import page
            self.send_data(200,"text/html; charset=utf-8",page(current_language()).encode(),
                           (("X-Frame-Options","DENY"),("Referrer-Policy","no-referrer")))
        elif self.path == "/marine/state":
            self.send_json(200,self.server.station.marine.snapshot())
        elif self.path.partition("?")[0] == "/marine/chart.png":
            image = self.server.station.marine.picture("small=1" in self.path)
            self.send_data(200 if image else 404,"image/png",image)
        elif self.path.startswith("/cw-qrz-photo/"):
            image = self.server.station.cw_directory.photo(self.path)
            self.send_data(200 if image else 404, "image/jpeg", image or b"",
                           (("X-Content-Type-Options", "nosniff"),))
        elif self.path == "/updates":
            from ic7300_update_page import page
            self.send_data(200, "text/html; charset=utf-8", page(current_language()).encode(),
                           (("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer")))
        elif self.path == "/updates.json":
            self.send_json(200, dict(ic7300_updates.service.status(), rxReady=ic7300_updates.rx_ready(self.server.station)))
        elif self.path.partition("?")[0] == "/rbn-spots":
            filters = parse_qs(urlsplit(self.path).query)
            band = filters.get("band", [""])[0]
            speed = filters.get("speed", [""])[0]
            try:
                direction = filters.get("dir", ["desc"])[0]
                if direction not in ("asc", "desc"):
                    raise ValueError("Direzione RBN non valida.")
                station = self.server.station
                only_mc = filters.get("mc", ["0"])[0] == "1"
                only_eqsl = filters.get("eqsl", ["0"])[0] == "1"
                only_cwqrs = filters.get("cwqrs", ["0"])[0] == "1"
                members, ag = station.marconi.members, station.eqsl.ag
                try:
                    cwqrs = {line.strip().upper() for line in station.marconi.path.with_name("cwqrs-members.txt").read_text().splitlines() if line.strip() and not line.startswith("#")}
                except OSError:
                    cwqrs = set()
                def membership(row):
                    call = row["call"].upper()
                    return (not only_mc or call in members) and (not only_eqsl or call in ag) and (not only_cwqrs or call in cwqrs)
                rbn_source = station.official_rbn if filters.get("source", ["official"])[0] == "official" else station.rbn
                if rbn_source is station.official_rbn:
                    rbn_source.start((station.state.get('callsign') or '').upper())
                if rbn_source is station.official_rbn and filters.get("reports") == ["1"]:
                    with station.lock:
                        own = (station.state.get("callsign") or "").upper()
                        locator = station.locator
                    payload = station.rbn_reports.query(filters, own, locator, membership)
                else:
                    payload = rbn_source.snapshot(band, speed, filters.get("sort", ["utc"])[0],
                                                  direction == "desc", filters.get("region", ["Global"])[0], membership)
            except ValueError as error:
                self.send_json(400, {"message": str(error)})
                return
            if only_cwqrs and not cwqrs:
                payload["status"] = "Elenco soci CWQRS non disponibile"
            station = self.server.station
            payload["spots"] = [dict(spot, eqsl=spot["call"].upper() in station.eqsl.ag, mc=station.marconi.members.get(spot["call"].upper()), cwqrs=spot["call"].upper() in cwqrs) for spot in payload["spots"]]
            self.send_json(200, payload)
        elif self.path.partition("?")[0] == "/dx-cluster":
            query = parse_qs(urlsplit(self.path).query)
            station = self.server.station
            with station.lock:
                call = station.state.get("callsign") or ""
            try:
                payload = station.dx_cluster.snapshot(call, query.get("band", [""])[0],
                                                      query.get("mode", [""])[0], int(query.get("minutes", ["15"])[0]))
            except ValueError as error:
                self.send_json(400, {"message": str(error)})
                return
            self.send_json(200, payload)
        elif self.path.partition("?")[0] == "/ft8-globe":
            query = parse_qs(urlsplit(self.path).query)
            station = self.server.station
            with station.lock:
                state = station.state.copy()
            origin, spots = ic7300_globe.points(state, query.get("cq") == ["1"])
            try:
                view = tuple(map(float, query["view"][0].split(","))) if "view" in query else origin or (20, 0)
                lat, lon = view
                pick = int(query["pick"][0]) if "pick" in query else None
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    raise ValueError
            except ValueError:
                self.send_json(400, {"message": "Vista del globo non valida"})
                return
            data = ic7300_globe.globe(origin, spots, lat, lon, pick, show_links=query.get("links") == ["1"])
            self.send_json(200, dict(data, view=view, pick=pick, locator=state.get("locator"), slot=state.get("slot")))
        elif self.path == "/sstv-gallery":
            self.send_data(200, "text/html; charset=utf-8", sstv_gallery())
        elif self.path == "/sstv-gallery.json":
            self.send_json(200, sstv_archive_entries())
        elif self.path.startswith("/sstv-images/"):
            name = self.path.removeprefix("/sstv-images/")
            if not SSTV_ARCHIVE_NAME.fullmatch(name):
                self.send_error(404)
                return
            try:
                png = (SSTV_ARCHIVE / name).read_bytes()
            except OSError:
                self.send_error(404)
                return
            self.send_data(200, "image/png", png)
        elif self.path.partition("?")[0] == "/sstv.png":
            station = self.server.station
            with station.lock:
                png = station.sstv_png if station.state["sstv"] else b""
            self.send_data(200 if png else 204, "image/png", png)
        elif self.path.partition("?")[0] == "/ft8-tone-suggest":
            query = parse_qs(self.path.partition("?")[2])
            parity = query.get("parity", [""])[0]
            station = self.server.station
            with station.lock:
                hz = station.state["rfHz"] or station.state["hz"]
                records = list(station.ft8_band_activity) if station.ft8 else []
                limits = station.state.get("ft8TxToneLimits")
            with station.audio_ready:
                pcm = b"".join(chunk for _, chunk in station.audio_chunks)
            if not limits:
                result = {"message": "Banda TX USB-D in attesa di lettura CI-V.", "clear": False}
            elif station.state["transmitting"] or len(pcm) < 4096:
                result = {"message": "Attendi audio RX per verificare il tono.", "clear": False}
            else:
                live = ic7300_ft8_tone.spectrum(pcm)
                check = query.get("check", [""])[0]
                if re.fullmatch(r"[0-9]{3,4}", check) and limits[0] <= int(check) <= limits[1]:
                    busy = ic7300_ft8_tone.current_activity(live, int(check))
                    result = {"clear": not busy, "message": f"{check} Hz occupato ora: chiedi un nuovo tono." if busy else ""}
                else:
                    result = ic7300_ft8_tone.suggest(records, time.time(), hz, parity, live=live, limits=limits)
            self.send_json(200, dict(result, hz=hz, parity=parity))
        elif self.path == "/eqsl-inbox":
            inbox=self.server.station.eqsl_inbox
            self.send_json(200,dict(message=inbox.message,rows=inbox.records()))
        elif self.path.startswith("/eqsl-card/"):
            try:
                self.send_data(200,"image/png",self.server.station.eqsl_inbox.card(self.path.rsplit("/",1)[1]))
            except (ValueError,OSError):self.send_error(404)
        elif self.path == "/eqsl":
            self.send_json(200,self.server.station.eqsl.status())
        elif self.path == "/qrz-log":
            self.send_json(200,self.server.station.ft8_auto.qrz_status())
        elif self.path.partition("?")[0] == "/mini-log.json":
            try:
                station = self.server.station
                payload = ic7300_minilog.touch_page(station.ft8_log_contents(), self.path.partition("?")[2], station.qso_geography, station.eqsl_inbox.state)
            except ValueError:
                self.send_error(400)
                return
            self.send_json(200, payload)
        elif self.path.partition("?")[0] == "/mini-log":
            try:
                station = self.server.station
                payload = ic7300_minilog.page(station.ft8_log_contents(), self.path.partition("?")[2],
                                              station.qso_geography, station.eqsl_inbox.state)
            except ValueError:
                self.send_error(400)
                return
            self.send_data(200, "text/html; charset=utf-8", payload, (("Cache-Control", "no-store"),))
        elif self.path == "/ft8-log.adi":
            self.send_data(200, "application/octet-stream", self.server.station.ft8_log_contents(),
                           (("Content-Disposition", 'attachment; filename="ic7300-ft8.adi"'),))
        elif self.path == "/rf-scope":
            scope = self.server.station.rf_snapshot()
            try:
                self.send_json(200, scope)
            except (BrokenPipeError, ConnectionResetError):
                pass  # The browser closed the panel during this single acquisition.
        elif self.path == "/audio-live":
            self.stream_audio()
        elif self.path == "/spectrum-pcm":
            station = self.server.station
            with station.lock:
                pcm, sequence = station.spectrum_pcm, station.spectrum_sequence
                active = station.digital_mode in SLOT_SECONDS and station.state["mode"] == "PKTUSB"
                period = SLOT_SECONDS.get(station.digital_mode, 15)
                slot, elapsed = (station.capture_slot, station.capture_elapsed) if active else ("", 0.0)
                preview = station.ft8_preview[1] if active and station.digital_mode == "FT8" and station.ft8_preview else "[]"
            self.send_data(200 if pcm else 204, "application/octet-stream", pcm,
                           (("X-PCM-Sequence", str(sequence)), ("X-FT8-Active", "1" if active else "0"), ("X-FT8-Slot", slot),
                            ("X-FT8-Elapsed", f"{elapsed:.3f}"), ("X-RX-Slot-Seconds", str(period)),
                            ("X-FT8-Preview", preview)))
        elif self.path in ("/state", "/slots"):
            station = self.server.station
            with station.lock:
                data = station.state.copy() if self.path == "/state" else list(station.history)
                if self.path == "/state":
                    data["ft8RecentTx"] = [tx.copy() for tx in station.ft8_recent_tx]
                    data["ft8RecentRx"] = list(station.ft8_recent_rx)
            if self.path == "/state":
                data["utc"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
                data["rttyPresetHz"] = rtty_preset(data["hz"]) if data["mode"] in RTTY_MODES and data["rfHz"] is None else None
                if not data.get("swrScan"):
                    data["swrScan"] = ic7300_radio_tools.ic7300_swr_scan.snapshot(station)
                data["ft8TxEnabled"] = station.transmitter.enabled
                data["ft8TxBusy"] = station.transmitter.lock.locked() and not data.get("marineRx")
                data["controllerVersion"] = ic7300_updates.VERSION
                data["updateAvailable"] = ic7300_updates.service.notification()
                data["updateAuthorizationRequested"] = ic7300_updates.service.authorization_pending()
                data["ft8AutoSettings"] = station.ft8_auto.settings.copy()
                data["ft8AutoTotal"] = sum(row.get("MODE") == "FT8" for row in ic7300_minilog.read_records(station.ft8_log_contents()))
                own=data.get("callsign","")
                if data.get("mode") not in ("CW", "CWR"):
                    data["cwRecognizedCalls"] = []
                cw_contacts_for_state(data, station.station_country, station.eqsl.ag)
                if data.get("cwAi"):
                    station.cw_ai.decorate(data, cw_contact_info, station.station_country, station.eqsl.ag)
                station.cw_directory.decorate(data)
                data["eqslTextCalls"]=station.eqsl.text_calls(data.get("cwText","") if data.get("mode") in ("CW","CWR") else data.get("rttyText","") if data.get("mode") in RTTY_MODES else "",own)
                data["eqslJs8Calls"]=station.eqsl.known_calls(" ".join(str(r.get("call","")) for r in data.get("js8Rows",[])),own)
                data["eqslAprsCalls"]=station.eqsl.known_calls(" ".join(str(r.get("call","")).split("-")[0] for r in data.get("aprsRows",[])),own)
                data["eqslSstvCalls"]=station.eqsl.known_calls(data.get("sstvOcrText",""),own)
                data["mskTxArmed"] = station.msk_tx.armed
                data["mskTxBusy"] = station.msk_tx.running
                if data["ft8"] or data.get("digitalMode") in ("WSPR","FT4","MSK144"):
                    data["ft8AG"] = station.eqsl.matches(data.get("messages",[]))
                if data["ft8"]:
                    data["ft8WorkedToday"] = ic7300_minilog.worked_today(
                        station.ft8_log_contents(), data["utc"][:10].replace("-", ""),
                        data["rfHz"] or data["hz"], ic7300_adif.BANDS)
            self.send_json(200, data)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/marine/control":
            try:
                origin = self.headers.get("Origin")
                if origin != "http://"+self.headers.get("Host","") and not (
                        origin is None and self.client_address[0]=="127.0.0.1"):
                    raise ValueError("Origine non valida")
                size = int(self.headers.get("Content-Length","0"))
                if self.headers.get_content_type()!="application/json" or not 0<size<=256:
                    raise ValueError("Richiesta non valida")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data,dict):
                    raise ValueError("Formato non valido")
                self.send_json(200,self.server.station.marine.control(data))
            except (ValueError,OSError) as exc:
                self.send_json(400,dict(message=str(exc)))
            return
        if getattr(self.server.station,"state",{}).get("marineRx") and self.path not in (
                "/language","/locator","/cw-clear"):
            self.send_json(409,dict(message="MARINE RX · arresta la ricezione prima di cambiare funzione"))
            return
        if self.path == "/updates.json":
            try:
                if self.headers.get_content_type() != "application/json":
                    raise ValueError("Formato non valido")
                origin = self.headers.get("Origin")
                if origin != "http://"+self.headers.get("Host", "") and not (origin is None and self.client_address[0] == "127.0.0.1"):
                    raise ValueError("Origine non valida")
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 512:
                    raise ValueError("Richiesta non valida")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Richiesta non valida")
                action = data.get("action")
                if action not in ("reserve-web", "release-web") and set(data) != {"action"}:
                    raise ValueError("Richiesta non valida")
                updater = ic7300_updates.service
                if action in ("reserve-web", "release-web", "claim", "finish"):
                    if self.client_address[0] != "127.0.0.1" or origin is not None:
                        raise ValueError("Autorizzazione locale richiesta")
                if action in ("authorize", "reserve-web"):
                    if not ic7300_updates.rx_ready(self.server.station):
                        self.send_json(409, {"message": "Disabilita TX RF e attendi RX / Disarm RF TX and wait for RX"})
                        return
                    if action == "reserve-web":
                        from ic7300_web_update import open_approval
                        updater.reserve_web(data)
                        try:
                            open_approval({k: data[k] for k in ("version", "sha256")}, data["job"])
                        except (OSError, RuntimeError, ValueError):
                            updater.release_web(data.get("job"))
                            self.send_json(409, {"message": "Approvazione locale non disponibile"})
                            return
                    else:
                        updater.request_authorization()
                elif action == "release-web":
                    updater.release_web(data.get("job"))
                elif action == "cancel-authorization":
                    updater.cancel_authorization()
                elif action in ("claim", "finish"):
                    if action == "claim":
                        self.send_json(200, {"claimed": updater.claim_authorization()})
                        return
                    updater.finish_authorization()
                else:
                    updater.start(action)
                self.send_json(202, ic7300_updates.service.status())
            except (ValueError, TypeError):
                self.send_json(400, {"message": "Richiesta non valida o aggiornamento in corso"})
            return
        if self.path not in ("/tune", "/antenna-tune", "/rf-tune", "/dx-config", "/dx-tune", "/step", "/mode", "/filter", "/rx", "/civ", "/clock", "/locator", "/ft8-tx", "/ft8-callsign", "/rf-power", "/ft8-log", "/data-mod", "/language", "/rtty-afc", "/rtty-profile", "/sstv-sync", "/cw-pitch", "/cw-afc", "/cw-afc-tone", "/cw-clear", "/cw-ai", "/cw-skimmer", "/cw-skimmer-tone", "/wspr-profile", "/js8-speed", "/js8-chat", "/js8-cq", "/js8-tx", "/msk-tx", "/ft8-peer", "/ft8-auto", "/controller-power", "/radio-tools", "/qrz-log", "/eqsl", "/eqsl-inbox"):
            self.send_error(404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(415)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 512:
                raise ValueError("Richiesta non valida")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Richiesta non valida")
            station = self.server.station
            if self.path == "/controller-power":
                if type(data.get("on")) is not bool:
                    raise ValueError("Stato ON/OFF non valido")
                with station.lock:
                    if not data["on"] and (station.state.get("transmitting") is not False
                            or station.transmitter.lock.locked() or station.msk_tx.running
                            or station.state.get("js8TxBusy") or station.state.get("antennaMeasuring")
                            or station.state.get("antennaComparing")):
                        self.send_json(409, {"message": "Attendere RX e fine delle operazioni"})
                        return
                    station.state["controllerStandby"] = not data["on"]
                self.send_json(200, {"controllerStandby": not data["on"]})
                return
            if station.state.get("controllerStandby"):
                self.send_json(409, {"message": "Controller in standby. Premere ON."})
                return
            if (station.state.get("swrScan") or {}).get("running") and (self.path != "/radio-tools" or data.get("action") not in ("swr-status","swr-cancel","swr")):
                self.send_json(409, {"message":"Scansione SWR in corso. Annulla RF per interrompere."})
                return
            if self.path == "/eqsl-inbox":
                origin=self.headers.get("Origin")
                if origin != "http://"+self.headers.get("Host","") and not (origin is None and self.client_address[0]=="127.0.0.1"):
                    raise ValueError("Origine non valida")
                if data.get("action")!="sync":raise ValueError("Azione non valida")
                inbox=station.eqsl_inbox;inbox.sync()
                self.send_json(200,dict(message=inbox.message,rows=inbox.records()))
                return
            if self.path == "/eqsl":
                origin=self.headers.get("Origin")
                if origin != "http://"+self.headers.get("Host","") and not (origin is None and self.client_address[0]=="127.0.0.1"):
                    raise ValueError("Origine non valida")
                self.send_json(200,station.eqsl.action(data))
                return
            if self.path == "/qrz-log":
                origin=self.headers.get("Origin")
                if origin != "http://"+self.headers.get("Host","") and not (origin is None and self.client_address[0]=="127.0.0.1"):
                    raise ValueError("Apri il Mini-log dall’indirizzo del pannello")
                action=data.get("action")
                if action not in ("qrz-key","qrz-verify","qrz-upload","qrz-test"):
                    raise ValueError("Operazione QRZ non valida")
                if action=="qrz-upload" and (data.get("confirmed") is not True or not station.ft8_auto.qrz_status()["verified"]):
                    raise ValueError("Verifica QRZ e conferma caricamento log")
                message=station.ft8_auto.qrz(action,data.get("key",""))
                self.send_json(200,dict(station.ft8_auto.qrz_status(),message=message))
                return
            if self.path == "/radio-tools":
                self.send_json(200, ic7300_radio_tools.execute(station,data))
                return
            if self.path == "/dx-config":
                if data.get("action") == "disconnect":
                    station.dx_cluster.disconnect()
                    self.send_json(200, {"message": "Disconnesso"})
                    return
                config = station.dx_cluster.configure(data.get("source"), data.get("host", ""), data.get("port", 7300))
                self.send_json(200, {"config": config})
                return
            if self.path == "/antenna-tune":
                if data.get("action") == "compare":
                    self.send_json(200, {"message": station.arm_antenna_compare()})
                    return
                if data.get("action") == "baseline":
                    if data.get("confirmed") is not True:
                        raise ValueError("Conferma portante di misura richiesta.")
                    self.send_json(200, {"message": station.measure_antenna_baseline()})
                    return
                if data.get("action") in ("toggle", "disable"):
                    action = data["action"]
                    message = station.start_antenna_tuner(toggle=action=="toggle", disable=action=="disable")
                    station.update(antennaResult=message)
                    self.send_json(200, {"message": message})
                    return
                if data.get("confirmed") is not True:
                    raise ValueError("Conferma accordatura richiesta.")
                message = station.start_antenna_tuner()
                station.update(antennaResult=message)
                self.send_json(200, {"message": message})
                return
            if self.path == "/rf-tune":
                hz = data.get("hz")
                if type(hz) is not int or not 30_000 <= hz <= 74_800_000:
                    raise ValueError("Frequenza fuori gamma")
                if not station.transmitter.lock.acquire(blocking=False):
                    raise ValueError("TX FT8 in corso o programmato")
                try:
                    if station.msk_tx.running:
                        raise ValueError("TX MSK144 in corso o programmato")
                    with station.lock:
                        frame = station.rf_scope.get("frame") or {}
                        low, high = frame.get("low"), frame.get("high")
                    if low is None or high is None or (low, high) != (data.get("low"), data.get("high")) or not low <= hz <= high:
                        raise ValueError("Scala RF cambiata: riprova sul panorama aggiornato")
                    actual = station.tune(hz, False, None, receive_only=True)
                finally:
                    station.transmitter.lock.release()
                self.send_json(200, {"hz": actual})
                return
            if self.path == "/dx-tune":
                hz = data.get("hz")
                if type(hz) is not int or not 30_000 <= hz <= 74_800_000:
                    raise ValueError("Spot fuori gamma o non disponibile")
                if data.get("source") in ("rbn", "rbn-official"):
                    host, port = self.server.server_address
                    if self.headers.get("Origin") != f"http://{host}:{port}":
                        raise ValueError("Apri RBN dall’indirizzo IPv4 del pannello.")
                    if station.msk_tx.running:
                        raise ValueError("TX MSK144 in corso o programmato.")
                    spot = (station.official_rbn if data.get("source") == "rbn-official" else station.rbn).find_spot(hz, data.get("call"))
                else:
                    spot = station.dx_cluster.find_spot(hz, data.get("call"), data.get("spotter"), data.get("utc"))
                if spot is None:
                    raise ValueError("Spot fuori gamma o non disponibile")
                mode = spot.get("radio_mode") or spot["mode"]
                applied_mode = ("PKTUSB" if mode in ("Q65", "PSK") else
                                mode if mode in (*RADIO_MODES, *SLOT_SECONDS, "SSB", "SSTV", "JS8", "APRS", "RPR") else None)
                if not station.transmitter.lock.acquire(blocking=False):
                    raise ValueError("TX FT8 in corso o programmato")
                try:
                    actual = station.tune(hz, False, None, digital=applied_mode, receive_only=True)
                    cw_detail = ""
                    if data.get("source") in ("rbn", "rbn-official") and applied_mode in ("CW", "CWR"):
                        actual, cw_detail = station.center_rbn_cw(hz)
                    with station.lock:
                        radio_mode = station.state["mode"]
                finally:
                    station.transmitter.lock.release()
                if applied_mode == "PKTUSB":
                    detail = f"{mode} RX · USB-D"
                elif applied_mode in (*SLOT_SECONDS, "SSTV"):
                    detail = f"{applied_mode} RX · {'USB-D' if radio_mode == 'PKTUSB' else radio_mode}"
                else:
                    detail = f"Modo confermato: {radio_mode}" if applied_mode else "Modo invariato"
                self.send_json(200, {"message": f"VFO confermato a {actual / 1e6:.6f} MHz · {detail}" + (f" · {cw_detail}" if cw_detail else ""),
                                     "hz": actual, "spotHz": hz, "cwCenter": cw_detail, "mode": radio_mode, "spotMode": applied_mode})
                return
            if self.path == "/sstv-sync":
                mode = data.get("mode")
                if mode not in SSTV_RX_MODES:
                    raise ValueError("Formato SSTV non valido")
                immediate = data.get("immediate", False)
                if type(immediate) is not bool:
                    raise ValueError("Comando SSTV non valido")
                with station.lock:
                    if not station.state["sstv"] or station.state["transmitting"]:
                        raise ValueError("Seleziona SSTV in ricezione")
                    if mode != "Auto":
                        station.remember_sstv_mode(mode)
                    station.state["sstvRxMode"] = mode
                    station.state["sstvSyncRequest"] += 1
                    station.state["sstvImmediate"] = immediate
                    station.state["sstvFinished"] = False
                self.send_json(200, {"message": "Sincronismo SSTV · " + mode})
                return
            if self.path == "/js8-cq":
                enabled = data.get("enabled")
                if type(enabled) is not bool:
                    raise ValueError("Filtro Solo CQ non valido")
                station.update(js8CqOnly=enabled)
                self.send_json(200, {"message": "Solo CQ attivo" if enabled else "Tutti i messaggi"})
                return
            if self.path == "/js8-tx":
                action = data.get("action")
                if action == "prepare":
                    self.send_json(200, station.js8_tx.prepare(data.get("call"), data.get("text")))
                elif action == "confirm":
                    message = station.js8_tx.start(data.get("token"), data.get("simulation"), data.get("load"))
                    self.send_json(200, {"message": message})
                elif action == "cancel":
                    station.js8_tx.cancel()
                    self.send_json(200, {"message": "Annullamento TX richiesto"})
                else:
                    raise ValueError("Comando TX JS8Call non valido")
                return
            if self.path == "/js8-chat":
                if "template" in data:
                    with station.lock:
                        draft = ic7300_js8.gateway_draft(data["template"], station.state.get("locator"),
                                                        station.state.get("callsign"), station.state["hz"])
                    self.send_json(200, {"call": "@APRSIS", "text": draft})
                    return
                row = station.simulate_js8_reply(data.get("call"), data.get("text"))
                self.send_json(200, {"message": "Risposta simulata · RX", "row": row})
                return
            if self.path == "/js8-speed":
                speed = data.get("speed")
                if not isinstance(speed, str) or speed not in ic7300_js8.SPEEDS:
                    raise ValueError("Velocità JS8Call non valida")
                with station.lock:
                    if station.state["js8Speed"] != speed:
                        station.state.update(js8Speed=speed, js8Rows=[], js8Status=f"Attesa audio · {speed}")
                self.send_json(200, {"message": "JS8Call · " + speed})
                return
            if self.path == "/wspr-profile":
                profile = data.get("profile")
                if profile not in ("Fast", "Standard"):
                    raise ValueError("Profilo WSPR non valido")
                station.update(wsprProfile=profile)
                self.send_json(200, {"message": "WSPR · "+profile})
                return
            if self.path == "/cw-clear":
                if data:
                    raise ValueError("CLR non accetta parametri")
                station.clear_cw()
                self.send_json(200, {"message": "CW · CLR"})
                return
            if self.path == "/cw-skimmer-tone":
                channel, tone = data.get("channel"), data.get("hz")
                if type(channel) is not int or channel not in (0, 1, 2):
                    raise ValueError("Decoder CW non valido")
                with station.lock:
                    state = station.state
                    if not state.get("cwSkimmer") or state.get("mode") not in ("CW", "CWR") or state.get("transmitting") is not False:
                        raise ValueError("Selezione disponibile in CW Skimmer RX")
                    if channel == 0:
                        tones = [None, None]
                    else:
                        # Manual markers follow the visible received audio spectrum.
                        low, high = 150, 2800
                        if type(tone) is not int or not low <= tone <= high:
                            raise ValueError(f"Tono fuori spettro CW ({low}–{high} Hz)")
                        tones = list(state.get("cwSkimmerTones", [None, None]))
                        other = 2-channel
                        if tones[other] is not None and state.get("cwAfc"):
                            # A new pick must keep the other channel on its actual tone.
                            tones[other] = next((r["hz"] for r in state.get("cwSkimmerRows", [])
                                                 if r["channel"] == other+1), tones[other])
                        if tones[other] is None:
                            candidates = [row['hz'] for row in state.get('cwSkimmerRows', []) if low <= row['hz'] <= high and abs(row['hz']-tone) >= 150]
                            fallback = max((low, high), key=lambda value: abs(value-tone))
                            tones[other] = candidates[0] if candidates else fallback
                        if abs(tones[other]-tone) < 150:
                            raise ValueError("Separare CW1 e CW2 di almeno 150 Hz")
                        tones[channel-1] = tone
                    # A repeated Auto also cancels a pending CW1/CW2 choice on other displays.
                    state.update(cwSkimmerTones=tones, cwSkimmerChannel=channel,
                                 cwSkimmerRevision=state["cwSkimmerRevision"]+1)
                self.send_json(200, {"message": "CW Skimmer Auto" if channel == 0 else f"CW{channel} · {tone} Hz"})
                return
            if self.path == "/cw-ai":
                enabled = data.get("enabled")
                if type(enabled) is not bool:
                    raise ValueError("Stato AI CW non valido")
                station.cw_ai.enable(enabled)
                self.send_json(200, {"message": "AI CW ON" if enabled else "AI CW OFF"})
                return
            if self.path == "/cw-skimmer":
                enabled = data.get("enabled")
                if type(enabled) is not bool:
                    raise ValueError("Stato CW Skimmer non valido")
                with station.lock:
                    s = station.state
                    s.update(cwSkimmer=enabled, cwSkimmerRows=[], cwSkimmerHeld=[],
                             cwSkimmerRevision=s["cwSkimmerRevision"]+1)
                self.send_json(200, {"message": "CW Skimmer ON" if enabled else "CW Skimmer OFF"})
                return
            if self.path == "/cw-afc-tone":
                with station.lock:
                    station.single_afc.select(station.state, data.get("hz"), data.get("vfo"))
                    message = station.state["cwAfcStatus"]
                self.send_json(200, {"message": message})
                return
            if self.path == "/cw-afc":
                enabled=data.get("enabled")
                if type(enabled) is not bool:raise ValueError("Stato AFC non valido")
                with station.lock:
                    station.state["cwAfc"] = enabled
                    station.single_afc.reset(station.state)
                self.send_json(200,{"message":"AFC CW ON" if enabled else "AFC CW OFF"})
                return
            if self.path == "/cw-pitch":
                pitch = data.get("hz")
                if type(pitch) is not int or pitch not in range(500, 901, 50):
                    raise ValueError("Tono CW da 500 a 900 Hz, a passi di 50 Hz")
                with station.lock:
                    station.state["cwPitchHz"] = pitch
                    station.single_afc.reset(station.state)
                self.send_json(200, {"message": f"Tono CW · {pitch} Hz"})
                return
            if self.path == "/rtty-profile":
                profile = data.get("profile")
                if not isinstance(profile, str) or profile not in ("AUTO", *RTTY_PROFILES):
                    raise ValueError("Profilo RTTY non valido")
                station.update(rttyProfile=profile)
                self.send_json(200, {"message": "RTTY · "+profile})
                return
            if self.path == "/rtty-afc":
                enabled = data.get("enabled")
                if type(enabled) is not bool:
                    raise ValueError("Stato AFC non valido")
                station.update(rttyAfc=enabled, rttyOffsetHz=0)
                self.send_json(200, {"message": "AFC RTTY ON" if enabled else "AFC RTTY OFF"})
                return
            if self.path == "/language":
                self.send_json(200, {"language": save_language(data.get("language"))})
                return
            if self.path == "/data-mod":
                source = data.get("source")
                if type(source) is not int or source not in (2, 3):
                    raise ValueError("Seleziona MIC/ACC o USB.")
                name = station.set_data_mod(source)
                self.send_json(200, {"message": f"DATA MOD confermato: {name}", "source": name})
                return
            if self.path == "/ft8-log":
                self.send_json(200, {"message": station.save_ft8_qso(data)})
                return
            if self.path == "/rf-power":
                percent = data.get("percent")
                if type(percent) is not int or not 0 <= percent <= 100:
                    raise ValueError("Potenza RF fuori intervallo")
                applied = station.set_rf_power(percent)
                self.send_json(200, {"message": f"Potenza RF confermata al {applied}%"})
                return
            if self.path == "/ft8-callsign":
                self.send_json(200, {"callsign": station.set_callsign(data.get("callsign"))})
                return
            if self.path == "/msk-tx":
                action = data.get("action")
                if action not in ("generate", "wav", "simulate", "send", "stop", "arm", "disarm"):
                    raise ValueError("Operazione MSK144 non valida.")
                if action not in ("generate", "wav"):
                    host, port = self.server.server_address
                    if self.headers.get("Origin") != f"http://{host}:{port}":
                        raise ValueError("Apri MSK144 TX dall’indirizzo IPv4 del pannello.")
                if action in ("stop", "arm", "disarm"):
                    if action == "stop":
                        station.msk_tx.cancel()
                    else:
                        station.msk_tx.arm(action == "arm")
                    self.send_json(200, {"message": "Annullamento richiesto" if action == "stop"
                                         else "TX MSK144 abilitato" if action == "arm"
                                         else "TX MSK144 disabilitato"})
                    return
                if action == "generate":
                    options = ic7300_msk_tx.messages(station.state.get("callsign"), station.locator,
                                                      data.get("other", ""), data.get("report", 0))
                    self.send_json(200, {"messages": options})
                    return
                period, text = data.get("period"), data.get("text")
                if action == "wav":
                    self.send_data(200, "audio/wav", ic7300_msk_tx.encode(text, period))
                    return
                retry, auto = data.get("retry"), data.get("auto")
                if type(retry) is not bool or type(auto) is not bool:
                    raise ValueError("Opzioni QSO non valide.")
                if (not isinstance(text, str) or len(text.split()) != 3 or
                        text.split()[1] != station.state.get("callsign")):
                    raise ValueError("Usa il nominativo configurato nel pannello.")
                station.msk_tx.start(data.get("hz"), period, data.get("parity"), text, retry, auto,
                                     simulation=action == "simulate", call_first=data.get("callFirst", True), max_attempts=data.get("maxAttempts", 3), watchdog=data.get("watchdog", 600), log_auto=data.get("logAuto", True), fixture=action == "simulate" and data.get("fixture") is True)
                self.send_json(202, {"message": "Sequenza MSK144 programmata"})
                return
            if self.path == "/ft8-auto":
                host, port = self.server.server_address
                if self.headers.get("Origin") != f"http://{host}:{port}":
                    raise ValueError("Apri FT8 dall’indirizzo IPv4 del pannello.")
                action = data.get("action")
                if action == "configure":
                    if station.transmitter.lock.locked():
                        raise ValueError("Annulla prima la sequenza")
                    station.ft8_auto.settings = station.ft8_auto.options(data)
                    message = "Impostazioni salvate"
                elif action in ("simulate", "start"):
                    station.ft8_auto.start(data, simulation=action == "simulate")
                    message = "Simulazione avviata" if action=="simulate" else "Automazione avviata"
                elif action == "stop":
                    station.transmitter.cancel.set()
                    message = "Annullamento richiesto"
                else:
                    raise ValueError("Operazione FT8 non valida")
                self.send_json(200, {"message":message})
                return
            if self.path == "/ft8-peer":
                host, port = self.server.server_address
                if self.headers.get("Origin") != f"http://{host}:{port}":
                    raise ValueError("Apri FT8 dall’indirizzo IPv4 del pannello.")
                call, hz = data.get("call"), data.get("hz")
                if not isinstance(call, str) or (call and not CALLSIGN.fullmatch(call)) or type(hz) is not int:
                    raise ValueError("Nominativo o frequenza FT8 non valido.")
                with station.lock:
                    if not station.ft8 or hz != (station.state["rfHz"] or station.state["hz"]):
                        raise ValueError("Modo o frequenza cambiato.")
                    station.ft8_selected_peer = (call, hz, time.monotonic()+300) if call else None
                    tone = data.get("tone")
                    if type(tone) is int and 0 < tone <= 3000:
                        station.state["ft8RxTone"] = tone
                self.send_json(200, {"call": call})
                return
            if self.path == "/ft8-tx":
                action = data.get("action")
                if action not in ("wav", "send", "stop", "check-send", "enable", "disable", "tone"):
                    raise ValueError("Operazione FT8 TX non valida")
                if action != "wav":
                    host, port = self.server.server_address
                    if self.headers.get("Origin") != f"http://{host}:{port}":
                        raise ValueError("Apri FT8 TX dall’indirizzo IPv4 del pannello.")
                    if action in ("enable", "disable"):
                        enabled = action == "enable"
                        station.transmitter.set_enabled(enabled)
                        self.send_json(200, {"enabled": enabled, "message":
                                            "TX RF abilitato" if enabled else "TX RF disattivato"})
                        return
                    if action == "check-send" and station.transmitter.enabled:
                        raise ValueError("Disattiva il TX RF per la prova di conferma.")
                    if action != "check-send" and not station.transmitter.enabled:
                        raise ValueError("TX RF disattivato sul controller.")
                if action == "stop":
                    station.transmitter.cancel.set()
                    self.send_json(200, {"message": "Annullamento TX richiesto"})
                    return
                if action == "tone":
                    tone = data.get("tone")
                    station.transmitter.set_tone(tone)
                    self.send_json(200, {"message": f"Prossimo tono TX · {tone} Hz"})
                    return
                repeat = data.get("repeat", False)
                auto = data.get("auto", False)
                ic7300_ft8_tx.validate_tone(data.get("tone"), station.state.get("ft8TxPassband"))
                wav = ic7300_ft8_tx.encode(data.get("text"), data.get("tone"))
                if action != "wav" and (type(repeat) is not bool or
                        repeat and not ic7300_ft8_tx.retry_contact(data["text"])):
                    raise ValueError("Ripetizione disponibile per CQ, locator o rapporto FT8.")
                if action != "wav" and (type(auto) is not bool or
                        auto and not ic7300_ft8_tx.retry_contact(data["text"], closing=True)):
                    raise ValueError("Messaggio iniziale non valido per TX sequenza auto.")
                if action == "wav":
                    self.send_data(200, "audio/wav", wav)
                elif action == "check-send":
                    if type(data.get("hz")) is not int or data.get("parity") not in ("even", "odd"):
                        raise ValueError("Frequenza o slot FT8 non valido.")
                    print(f"Prova Conferma TX FT8 · {data['text']} · {data['tone']} Hz audio · "
                          f"VFO {data['hz']} Hz · nessuno slot programmato", flush=True)
                    self.send_json(200, {"message": "Conferma verificata. Nessuno slot programmato."})
                else:
                    if station.ft8_auto.upload_lock.locked():
                        raise ValueError("Attendi fine upload QRZ")
                    station.transmitter.start(wav, data.get("parity"), data.get("hz"), data["text"], repeat, auto, data["tone"])
                    self.send_json(202, {"message": "Sequenza TX automatica attiva" if auto else "Ripetizione FT8 attiva · max 3 invii" if repeat
                                         else "Un solo slot FT8 programmato"})
                return
            if self.path == "/filter":
                number = data.get("filter")
                if type(number) is not int or number not in (1, 2, 3):
                    raise ValueError("Filtro non valido")
                self.send_json(200, {"message": station.set_filter(number)})
                return
            if self.path == "/locator":
                locator = data.get("locator")
                if not isinstance(locator, str):
                    raise ValueError("Locator non valido")
                self.send_json(200, {"message": station.set_locator(locator.strip().upper())})
                return
            if self.path == "/clock":
                self.send_json(200, {"message": station.sync_radio_clock()})
                return
            if self.path == "/civ":
                baud = data.get("baud")
                if type(baud) is not int or baud not in CIV_BAUD_RATES:
                    raise ValueError("Velocità CI-V non valida")
                self.send_json(200, {"message": station.set_baud(baud)})
                return
            if self.path == "/rx":
                control = data.get("control")
                if control not in ("ATT", "PREAMP", "NB", "NR"):
                    raise ValueError("Controllo RX non valido")
                self.send_json(200, {"message": station.toggle_rx(control)})
                return
            if self.path == "/mode":
                mode = data.get("mode")
                if mode not in (*RADIO_MODES, *SLOT_SECONDS, "SSB", "SSTV", "JS8", "APRS", "RPR"):
                    raise ValueError("Modo non valido")
                self.send_json(200, {"message": station.set_mode(mode)})
                return
            if self.path == "/step":
                size, count = data.get("size"), data.get("count")
                if type(size) is not int or size not in VFO_STEPS or type(count) is not int or not 1 <= abs(count) <= 20:
                    raise ValueError("Passo non valido")
                actual, rf = station.step(size * count)
                self.send_json(200, {"message": f"VFO confermato a {actual / 1e6:.6f} MHz",
                                     "hz": actual, "rfHz": rf})
                return
            hz = data.get("hz")
            if type(hz) is not int or not 30_000 <= hz <= 74_800_000:
                raise ValueError("Frequenza fuori intervallo")
            trv = data.get("trv")
            if trv is not None and (type(trv) is not int or trv not in TRV_PROFILES or hz != TRV_IF):
                raise ValueError("Profilo TRV non valido")
            digital = data.get("digital")
            if digital is not None and (digital not in ("FT4", "WSPR", "SSTV", "MSK144", "JS8", "APRS", "RPR", *RTTY_MODES) or trv is not None):
                raise ValueError("Modo digitale non valido per la sintonia")
            actual = self.server.station.tune(hz, data.get("usb") is True, trv, digital)
            self.send_json(200, {"message": f"VFO confermato a {actual / 1e6:.6f} MHz"})
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            self.send_json(400, {"message": str(error)})

    def log_message(self, format, *args):
        pass


def serve_hotspot(station, host, port):
    while True:
        try:
            server = http.server.ThreadingHTTPServer((host, port), Handler)
            break
        except OSError as exc:
            if exc.errno != errno.EADDRNOTAVAIL:
                raise
            time.sleep(1)
    with server:
        server.station = station
        print(f"IC-7300 Hotspot: http://{host}:{port}", flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description="Dashboard locale IC-7300 e FT8")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--hotspot-bind")
    parser.add_argument("--local-touch", action="store_true")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--serial", default="/dev/ttyUSB0")
    parser.add_argument("--audio", default="plughw:CARD=CODEC,DEV=0")
    parser.add_argument("--decoder", default="jt9")
    parser.add_argument("--enable-ft8-tx", action="store_true")
    args = parser.parse_args()
    if args.hotspot_bind and args.bind in ("", "0.0.0.0", args.hotspot_bind):
        parser.error("--hotspot-bind richiede un indirizzo distinto da --bind")
    baud_file = pathlib.Path.home() / ".config" / "ic7300-web" / "civ-baud"
    station = Station(args.serial, args.audio, args.decoder, baud_file, args.enable_ft8_tx)
    def stop_server(signum, frame):
        station.marine.save_session()
        station.transmitter.cancel.set()
        raise SystemExit

    signal.signal(signal.SIGTERM, stop_server)
    with http.server.ThreadingHTTPServer((args.bind, args.port), Handler) as server:
        server.station = station
        for worker in (station.poll, station.capture_slots, station.cw_skimmer_loop, station.cw_ai.run, station.decode_slots, station.decode_msk_stream, station.decode_js8_stream, station.decode_aprs_stream,
                       station.poll_clock, ic7300_updates.service.periodic):
            threading.Thread(target=worker, daemon=True).start()
        if args.hotspot_bind:
            threading.Thread(target=serve_hotspot, args=(station, args.hotspot_bind, args.port), daemon=True).start()
        if args.local_touch and args.bind not in ("", "0.0.0.0", "127.0.0.1"):
            threading.Thread(target=serve_hotspot, args=(station, "127.0.0.1", args.port), daemon=True).start()
        print(f"IC-7300 Web: http://{args.bind}:{args.port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
