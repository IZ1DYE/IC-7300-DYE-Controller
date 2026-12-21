"""Estimate FT8 audio channel occupancy from recent receive slots."""
import numpy as np

RATE = 12000
FFT = 2048
FREQUENCIES = np.fft.rfftfreq(FFT, 1/RATE)
WINDOW = np.hanning(FFT)
BASELINE = (FREQUENCIES >= 500) & (FREQUENCIES <= 2600)


def spectrum(pcm):
    # The final 1.5 s of the decoder WAV is padding, outside this analysis.
    samples = np.frombuffer(pcm, dtype="<i2", count=min(len(pcm)//2, RATE*13))
    windows = np.lib.stride_tricks.sliding_window_view(samples, FFT)[::FFT//2]
    power = np.abs(np.fft.rfft(windows * WINDOW, axis=1))**2
    level = np.percentile(power, 80, axis=0)
    return 10*np.log10(np.maximum(level, 1)/max(1, np.median(level[BASELINE])))


def current_activity(levels, tone):
    region = (FREQUENCIES >= tone-15) & (FREQUENCIES <= tone+60)
    return bool(np.max(levels[region]) > 15)


def suggest(entries, now, hz, parity, live=None, limits=(500, 2400)):
    recent = [(stamp, levels, tones) for stamp, dial, levels, tones in entries
              if dial == hz and 0 <= now-stamp <= 180][-6:]
    if len(recent) < 2:
        return {"message":"Servono almeno due slot RX recenti sulla frequenza corrente."}
    same_turn = [row for row in recent if int(row[0]//15)%2 == (parity=="odd")]
    preferred = same_turn if parity in ("even","odd") and same_turn else recent
    all_levels = np.vstack([levels for _, levels, _ in recent])
    selected_levels = np.vstack([levels for _, levels, _ in preferred])
    clean = []
    ranked = []
    low, high = limits
    for tone in range((low + 24) // 25 * 25, high + 1, 25):
        if live is not None and current_activity(live, tone):
            continue
        # A reported FT8 tone is the low end of a roughly 50 Hz signal.
        region = (FREQUENCIES >= tone-20) & (FREQUENCIES <= tone+70)
        worst = float(np.max(all_levels[:,region]))
        typical = float(np.median(np.max(selected_levels[:,region],axis=1)))
        quietness = (.7*worst+.3*typical, abs(tone-1500), tone)
        near = sum(any(abs(tone-other)<80 for other in tones) for _, _, tones in recent)
        overlap = sum(any(abs(tone-other)<55 for other in tones) for _, _, tones in preferred)
        if not near and worst <= 10:
            clean.append(quietness)
        ranked.append((overlap, near, *quietness))
    if not ranked:
        return {"message":"Nessun tono libero nello spettro RX attuale."}
    if clean:
        tone = min(clean)[-1]
        detail = f"stimato libero su {len(recent)} slot RX"
        quality = "clear"
    else:
        overlap, near, _, _, tone = min(ranked)
        detail = f"meno occupato su {len(recent)} slot RX · verifica il waterfall"
        if overlap:
            detail += f" · sovrapposizioni in {overlap}/{len(preferred)} slot del turno"
        quality = "best_effort"
    return {"tone":tone,"slots":len(recent),"quality":quality,"message":f"{tone} Hz · {detail}"}
