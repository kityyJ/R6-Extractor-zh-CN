import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.audio_library import sound_folder, write_clips


class AudioFoldersTest(unittest.TestCase):
    def test_categories(self):
        cases = {
            "WPN_Grenade_Explosion": "爆炸音效",
            "手雷爆炸": "爆炸音效",
            "playerFootStep_Run": "脚步音效",
            "WPN_Reload_Tactical": "换弹音效",
            "SFX_WeaponFire_A": "枪声音效",
            "SFX_Breach_A": "破墙音效",
            "SFX_Ambience_Room": "环境音效",
            "UI_Select": "界面音效",
            "Music_Intro": "背景音乐",
            "building": "未分类音效",
            "": "未分类音效",
        }
        for label, expected in cases.items():
            with self.subTest(label=label):
                self.assertEqual(sound_folder(label), expected)

    def test_mixed_export_duplicates_preview_and_wem(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()):
            root = Path(directory)
            game = root / "game"
            game.mkdir()
            archive = game / "sounds.forge"
            archive.write_bytes(b"fake")
            stamp = archive.stat()
            rows = [["sounds.forge", "01", 4, "Grenade_Explosion"], ["sounds.forge", "02", 4, ""]]
            request = root / "request.json"
            output = root / "exports"
            wav = root / "decoded.wav"
            wav.write_bytes(b"decoded")
            payload = {"mode": "wav", "target": str(output), "categorize": True, "rows": rows,
                       "stamps": {archive.name: [stamp.st_size, stamp.st_mtime_ns]}}
            def run():
                request.write_text(json.dumps(payload), encoding="utf-8")
                write_clips(game, request)
            with patch("src.audio_library.read_clip", return_value=b"original"), patch("src.audio_library.wem_to_wav", return_value=wav):
                run()
                existing = output / "爆炸音效" / "01_Grenade_Explosion.wav"
                self.assertEqual(existing.read_bytes(), b"decoded")
                existing.write_bytes(b"keep")
                run()
                self.assertEqual(existing.read_bytes(), b"keep")
                self.assertEqual(existing.with_name("01_Grenade_Explosion_2.wav").read_bytes(), b"decoded")
                self.assertTrue((output / "未分类音效" / "02.wav").is_file())
                payload["mode"] = "wem"
                run()
                self.assertEqual(existing.with_suffix(".wem").read_bytes(), b"original")
                payload.update(mode="preview", target=str(root / "preview.wav"))
                run()
                self.assertEqual((root / "preview.wav").read_bytes(), b"decoded")
                payload.update(mode="wem", target=str(output), categorize=False)
                run()
                self.assertTrue((output / "sounds" / "01_Grenade_Explosion.wem").is_file())
