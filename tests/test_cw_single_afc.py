"""Receive-only checks for single CW tuning, including the touchscreen callback."""
import ast
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

import numpy as np

APP = Path(__file__).resolve().parents[1] / 'app'
sys.path.insert(0, str(APP))
import ic7300_deepcw as ai
from ic7300_cw_afc import SingleAFC


def pcm(*tones):
    t = np.arange(6000) / 12000
    y = np.zeros_like(t)
    for freq, amplitude in tones:
        y += amplitude * np.sin(2 * np.pi * freq * t)
    return y.astype('<i2').tobytes()


class SingleAFCTest(unittest.TestCase):
    def setUp(self):
        self.st = dict(hz=7032000, cwPitchHz=600, mode='CW', cwSide='USB',
                       cwAfc=True, filterHz=1200, transmitting=False,
                       cwAi=True, cwSkimmer=False, cwText='CQ', cwRecognizedCalls=['AA1AA'])
        self.afc = SingleAFC()
        self.afc.reset(self.st)

    def select(self, tone=600):
        self.afc.select(self.st, tone, self.st['hz'])

    def feed(self, *tones, n=4):
        buf = pcm(*tones) * n
        for i in range(0, len(buf), 480):
            self.afc.feed(self.st, buf[i:i+480])
        return self.st['cwAfcDecodeHz']

    def test_selected_quiet_station_held_across_key_up_and_ai_switches(self):
        self.select(597)
        for delta in (50, 100, -100, 14):
            other = 600 + delta, 9000
            self.assertEqual(self.feed((600, 500), other), 600)
            self.st['cwAi'] = not self.st['cwAi']
            self.assertEqual(self.feed(other, n=16), 600)
            self.assertIsNone(self.st['cwAfcTone'])
            self.assertEqual(ai.tones(self.st), [(0, 600)])
        self.assertEqual(self.feed((604, 800), (650, 4000)), 604)
        self.assertEqual(self.st['cwText'], 'CQ')
        self.assertEqual(self.st['cwRecognizedCalls'], ['AA1AA'])

    def test_return_to_clicked_peak_after_off_centre_keying(self):
        self.select(655)
        self.assertEqual(self.feed((646, 1000)), 646)
        self.assertEqual(self.feed((700, 5000)), 646)
        self.assertEqual(self.feed((656, 2500), n=1), 646)
        self.assertEqual(self.feed((656, 2500), n=3), 656)
        self.assertEqual(self.feed((670, 4000)), 656)

    def test_no_drift_to_new_station_and_reselect(self):
        self.select(500)
        self.assertEqual(self.feed((502, 500)), 502)
        context = ai.context(self.st)
        for hz in range(504, 572, 2):
            self.assertLessEqual(self.feed((hz, 1500)), 510)
        self.assertEqual(ai.context(self.st), context)
        self.select(1110)
        self.assertNotEqual(ai.context(self.st), context)
        self.assertEqual(self.feed((1104, 600)), 1104)

    def test_dial_prediction_does_not_write_vfo(self):
        for mode, side, sign in [('CW', 'USB', -1), ('CWR', 'LSB', 1)]:
            self.st.update(mode=mode, cwSide=side, hz=7032000)
            self.select()
            for step in (50, 100, 0, -100, -50, 0):
                self.st['hz'] = 7032000 + step
                self.afc.sync(self.st)
                predicted = 600 + sign * step
                self.assertEqual(ai.tones(self.st), [(0, predicted)])
                self.assertEqual(self.feed((predicted, 500), (820, 5000)), predicted)
                self.assertEqual(self.st['hz'], 7032000 + step)
            self.st['hz'] += 301
            self.afc.sync(self.st)
            self.assertIsNone(self.st['cwAfcDecodeHz'])
            self.assertFalse(self.st['cwAfcManual'])

    def test_automatic_capture_then_hold_and_noise_rejection(self):
        rng = np.random.default_rng(42)
        noise = rng.normal(0, 200, 12000*8).astype('<i2').tobytes()
        self.afc.feed(self.st, noise)
        self.assertIsNone(self.st['cwAfcDecodeHz'])
        self.assertIsNone(self.feed((702, 1500), n=1))
        self.assertEqual(self.feed((650, 3000)), 650)
        self.assertEqual(self.feed((600, 4000)), 650)
        self.assertEqual(self.feed(n=8), 650)
        self.assertEqual(self.feed((648, 1500)), 648)

    def test_invalid_or_stale_select_cannot_move_marker(self):
        self.select(715)
        for tone, dial in [(149, 7032000), (2801, 7032000), (700, 7032100),
                           (600., 7032000), (True, 7032000), (600, None)]:
            with self.assertRaises(ValueError):
                self.afc.select(self.st, tone, dial)
        for field in ('cwSkimmer', 'controllerStandby', 'transmitting', 'cwAfc', 'rfHz', 'mode'):
            s = dict(self.st)
            s[field] = dict(cwAfc=False, mode='USB', rfHz=50000000).get(field, True)
            with self.assertRaises(ValueError):
                self.afc.select(s, 600, s['hz'])
        self.assertEqual(self.st['cwAfcDecodeHz'], 715)

    def test_pause_no_partial_window_across_skimmer_or_tx(self):
        self.select(600)
        self.afc.feed(self.st, pcm((606, 2000))[:1200])
        self.st.update(cwSkimmer=True, cwSkimmerRows=[{'channel': 2, 'hz': 901}])
        self.assertEqual(self.feed((606, 2000)), 600)
        self.assertEqual(ai.tones(self.st), [(2, 901)])
        self.st.update(cwSkimmer=False, transmitting=True)
        self.assertEqual(self.feed((606, 2000)), 600)
        self.assertFalse(self.afc.pending)
        self.st.update(transmitting=False)
        self.assertEqual(self.feed((606, 2000)), 606)
        self.st.update(cwAfc=False)
        self.afc.reset(self.st)
        self.assertIsNone(self.feed((606, 2000)))
        self.assertEqual(ai.tones(self.st), [(0, 600)])

    def test_touch_waterfall_ignores_stronger_neighbour(self):
        from PIL import Image
        path = APP / 'ic7300-kuman.py'
        tree = ast.parse(path.read_text(encoding="utf-8"))
        nodes = [n for n in tree.body if getattr(n, 'name', '') == 'update_waterfall'
                 or (isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in ('WINDOW', 'FREQUENCY_BINS'))]
        env = dict(np=np, Image=Image)
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), env)
        bins = env['FREQUENCY_BINS']
        pitch = bins[89] * 12000 / 2048
        other = bins[97] * 12000 / 2048
        image = Image.new("RGB", (448, 51))
        update = env["update_waterfall"]
        update(pcm((pitch, 1000), (other, 4000))[:4096], image, cw=True, pitch=pitch, held=True)
        self.assertEqual(image.getpixel((89, 0)), (255, 195, 55))
        self.assertNotEqual(image.getpixel((97, 0)), (255, 195, 55))
        update(pcm((other, 4000))[:4096], image, cw=True, pitch=pitch, held=True)
        self.assertNotEqual(image.getpixel((97, 0)), (255, 195, 55))

    def test_touch_calls_only_audio_endpoint_when_afc_selected(self):
        path = APP / 'ic7300-kuman.py'
        node = next(n for n in ast.parse(path.read_text(encoding="utf-8")).body
                    if getattr(n, 'name', '') == 'center_cw')
        mock = Mock(return_value={'message': 'ok'})
        env = {'post': mock}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), 'exec'), env)
        self.assertEqual(env['center_cw'](self.st, 627), ('ok', True))
        mock.assert_called_once_with('/cw-afc-tone', {'hz': 627, 'vfo': 7032000})
        self.st['transmitting'] = True
        self.assertFalse(env['center_cw'](self.st, 611)[1])
        self.assertEqual(mock.call_count, 1)


if __name__ == '__main__':
    unittest.main()
