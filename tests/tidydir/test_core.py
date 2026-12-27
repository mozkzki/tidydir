import json
import os
import shutil
from unittest.mock import Mock

import pytest
from tidydir import core
from tidydir.core import organize, _get_path


class TestCore:
    def test_organize(self):
        # -------------------
        # 実行前
        # -------------------
        # tests/data-org
        # ├── IMG_2031.jpg
        # ├── IMG_2031a.jpg
        # ├── IMG_2031b.jpg
        # ├── IMG_2031b.HEIC  ※対象外の拡張子なので移動されない
        # ├── exifcleaner-for-mac-Hero.jpeg  ※Exifが無いので移動されない
        # └── sub
        #      └── IMG_2031.mov  ※サブディレクトリは移動されない
        #
        # ↓
        #
        # -------------------
        # 実行後
        # -------------------
        # tests/data-tmp
        # └── 2022-08-21
        #      ├── 2022-08-21_10-13-58.jpg
        #      ├── 2022-08-21_10-13-58-01.jpg  ※撮影日時が同じファイルは別名で保存
        #      └── 2022-08-21_10-13-58-02.jpg  ※撮影日時が同じファイルは別名で保存

        if os.path.exists("tidydir.db"):
            os.remove("tidydir.db")
        if os.path.exists("./tests/data-tmp"):
            shutil.rmtree("./tests/data-tmp")
        os.mkdir("./tests/data-tmp")
        os.mkdir("./tests/data-tmp/2022-12-27")

        organize("./tests/data-org", "./tests/data-tmp")

        file_count = sum(
            os.path.isfile(os.path.join("./tests/data-tmp/2022-12-27", name))
            for name in os.listdir("./tests/data-tmp/2022-12-27")
        )
        assert file_count == 3

        assert (
            os.path.exists("./tests/data-tmp/2022-12-27/2022-12-27_11-34-49.MOV")
            is True
        )
        assert (
            os.path.exists("./tests/data-tmp/2022-12-27/2022-12-27_11-34-49-01.MOV")
            is True
        )
        assert (
            os.path.exists("./tests/data-tmp/2022-12-27/2022-12-27_11-34-49-02.MOV")
            is True
        )

    def test_notification_total_size(self, tmp_path, monkeypatch, capsys):
        source = tmp_path / "source"
        output = tmp_path / "output"
        source.mkdir()
        output.mkdir()
        monkeypatch.setattr(core, "DB_NAME", str(tmp_path / "tidydir.db"))
        monkeypatch.setattr(core, "LINE_POST_URL", "https://example.invalid/line")
        monkeypatch.setattr(core, "SLACK_POST_URL", "https://example.invalid/slack")
        post = Mock()
        monkeypatch.setattr(core.requests, "post", post)
        monkeypatch.setattr(
            core.Media,
            "_get_shooting_datetime_str",
            lambda self, path: "2022:12:27 11:34:49" if path.name == "a.mov" else "",
        )

        (output / "a.mov").write_bytes(b"a" * 1000)
        (output / "b.mov").write_bytes(b"b" * 24)
        (output / "old").mkdir()
        (output / "old" / "c.mov").write_bytes(b"c" * 500)
        organize(str(source), str(output))

        summary = capsys.readouterr().out.strip()
        assert "2 files moved." in summary
        assert "Total size: 1,024 B" in summary
        assert "2022-12-27 (count: 1)" in summary
        assert "撮影日不明 (count: 1)" in summary
        assert post.call_count == 2
        urls = {call.args[0] for call in post.call_args_list}
        assert urls == {core.LINE_POST_URL, core.SLACK_POST_URL}
        for call in post.call_args_list:
            assert summary in json.loads(call.kwargs["data"])["message"]

        post.reset_mock()
        organize(str(source), str(output))
        post.assert_not_called()
        assert capsys.readouterr().out == ""

    def test_get_path_error1(self):
        with pytest.raises(FileNotFoundError):
            _get_path("./tests/hoge")

    def test_get_path_error2(self):
        with pytest.raises(Exception):
            _get_path("./tests/core_test.py")
