import unittest
from desktop.zh_log import LogBuffer, translate_log_line


class ChineseLogTest(unittest.TestCase):
    def test_split_lines_preserve_paths(self):
        log = LogBuffer()
        self.assertEqual(log.feed("    Sta"), "")
        self.assertEqual(log.feed("tus: indexed\r\nIndex"), "    状态：已建立索引\n")
        self.assertEqual(log.feed("ing D:/Siege test/datapc64.forge", final=True),
                         "正在建立索引：D:/Siege test/datapc64.forge")

    def test_localized_detail_and_raw_data(self):
        self.assertEqual(translate_log_line("FileNotFoundError: vgmstream-cli is missing."),
                         "找不到文件：找不到 vgmstream-cli 音频解码器。")
        self.assertEqual(translate_log_line("Decoded 7 stream(s) to D:/my files"),
                         "已解码 7 条音频到 D:/my files")
        self.assertEqual(translate_log_line("unknown custom data"), "unknown custom data")
