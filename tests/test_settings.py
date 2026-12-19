import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlencode
from wsgiref.util import setup_testing_defaults

import bottle

import main
import player


PNG = b"\x89PNG\r\n\x1a\n" + b"icon fixture"


class StationSettingsTest(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enter_patch(TemporaryDirectory()))
        self.config = directory / "stations.json"
        self.icons = directory / "station-icons"
        self.initial = [
            {"id": 2, "name": "Café Radio", "url": "https://radio.example/live", "icon": ""},
            {"id": 8, "name": "News", "url": "https://news.example/live", "icon": "/static/news.png"},
        ]
        self.config.write_text(json.dumps({"stations": self.initial}), encoding="utf-8")
        self.enter_patch(patch.object(player, "STATIONS_PATH", self.config))
        self.enter_patch(patch.object(player, "ICONS_DIR", self.icons))
        self.enter_patch(patch.object(main, "ICONS_DIR", self.icons))
        self.radio = player.Player()
        self.enter_patch(patch.object(main, "mplayer", self.radio))
        self.radio._now_playing = "Café Radio"
        self.radio.pid = 42
        self.kill = self.enter_patch(patch.object(player.os, "kill"))
        self.process = self.enter_patch(patch.object(player.subprocess, "Popen"))
        self.addCleanup(setattr, self.radio, "pid", None)

    def enter_patch(self, context):
        value = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        return value

    def request(self, path, fields=None, image=None, query="", **overrides):
        environ = {}
        setup_testing_defaults(environ)
        environ.update(PATH_INFO=path, QUERY_STRING=query)
        if fields is not None:
            environ["HTTP_HOST"] = "192.168.0.1:8080"
            origin = overrides.pop("HTTP_ORIGIN", "http://192.168.0.1:8080")
            if origin is not None:
                environ["HTTP_ORIGIN"] = origin
            if image is None:
                body = urlencode(fields).encode()
                content_type = "application/x-www-form-urlencoded"
            else:
                parts = [
                    f'--test-boundary\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n'
                    f'{value}\r\n'.encode()
                    for key, value in fields.items()
                ]
                parts += [
                    b'--test-boundary\r\nContent-Disposition: form-data; name="image"; filename="icon.png"\r\n'
                    b"Content-Type: image/png\r\n\r\n" + image + b"\r\n",
                    b"--test-boundary--\r\n",
                ]
                body = b"".join(parts)
                content_type = "multipart/form-data; boundary=test-boundary"
            environ.update(
                REQUEST_METHOD="POST", CONTENT_TYPE=content_type, CONTENT_LENGTH=str(len(body))
            )
            environ["wsgi.input"] = io.BytesIO(body)
        environ.update(overrides)
        status = []
        result = bottle.default_app()(
            environ, lambda line, headers, exc_info=None: status.append(int(line.split()[0]))
        )
        try:
            return status[0], b"".join(result)
        finally:
            if hasattr(result, "close"):
                result.close()
            for upload in environ.get("bottle.request.files", {}).values():
                upload.file.close()
            if "bottle.request.body" in environ:
                environ["bottle.request.body"].close()

    def edit(self, image=None, **changes):
        fields = {"action": "edit", "name": "Café Radio", "url": "https://radio.example/new"}
        fields.update(changes)
        return self.request("/settings/2", fields, image=image)

    def test_edit_list_upload_download_keep_and_clear(self):
        status, html = self.request("/settings", query="edit=2")
        self.assertEqual(status, 200)
        self.assertIn(b"Remove station", html)
        self.assertIn(b"https://radio.example/live", html)
        self.assertEqual(self.edit(image=PNG)[0], 303)
        station = self.radio.get_station("Café Radio")
        self.assertEqual(station["url"], "https://radio.example/new")
        self.assertEqual(self.request(station["icon"]), (200, PNG))
        self.assertEqual(self.edit()[0], 303)
        self.assertEqual(self.radio.get_station("Café Radio")["icon"], station["icon"])

        with patch.object(player, "download_icon", return_value=PNG) as download:
            self.assertEqual(self.edit(icon_url="https://radio.example/logo.png")[0], 303)
            download.assert_called_once_with("https://radio.example/logo.png")
        self.assertNotEqual(self.radio.get_station("Café Radio")["icon"], station["icon"])
        self.assertEqual(self.edit(clear_icon="1")[0], 303)
        self.assertEqual(self.radio.get_station("Café Radio")["icon"], "")
        self.assertEqual([station["id"] for station in self.radio.get_station_list()], [2, 8])
        self.assertEqual(player.Player().get_station_list(), self.radio.get_station_list())
        self.kill.assert_not_called()
        self.process.assert_not_called()

    def test_removal_commits_before_stopping_active_station(self):
        inactive = {"action": "remove", "name": "News"}
        active = {"action": "remove", "name": "Café Radio"}
        with patch.object(Path, "replace", side_effect=PermissionError):
            self.assertEqual(self.request("/settings/2", active)[0], 500)
        self.assertEqual(self.radio.get_station_list(), self.initial)
        self.assertEqual(self.request("/settings/8", inactive)[0], 303)
        self.kill.assert_not_called()
        self.assertEqual(self.request("/settings/2", active)[0], 303)
        self.kill.assert_called_once_with(42, 9)
        self.assertEqual(self.radio.get_station_list(), [])
        self.assertEqual(player.Player().get_station_list(), [])
        self.assertEqual(self.radio.get_active_station(), "nothing...")

    def test_invalid_changes_and_rollback_preserve_station(self):
        original = self.config.read_bytes()
        self.assertEqual(self.edit(name="Previous owner")[0], 400)
        self.assertEqual(self.edit(url="https://news.example/live")[0], 400)
        self.assertEqual(self.edit(image=b"bad upload")[0], 400)
        self.assertEqual(self.edit(image=PNG, clear_icon="1")[0], 400)
        with patch.object(Path, "replace", side_effect=PermissionError):
            self.assertEqual(self.edit(image=PNG)[0], 500)
        self.assertEqual(list(self.icons.iterdir()), [])
        self.assertEqual(self.config.read_bytes(), original)
        self.assertEqual(self.radio.get_station_list(), self.initial)
        self.kill.assert_not_called()

    def test_existing_add_form(self):
        self.assertIn(b"Search FMSTREAM", self.request("/settings", query="add=1")[1])
        self.assertEqual(
            self.request("/settings", {"name": "Classical", "url": "https://classical.example/live"})[0],
            303,
        )
        self.assertEqual(self.radio.get_station("Classical")["id"], 9)

    def test_request_limit_before_body_read(self):
        body = io.BytesIO(b"unread form data")
        for path in ("/settings", "/settings/2"):
            for headers, expected in (
                ({"CONTENT_LENGTH": str(main.MAX_SETTINGS_BODY + 1)}, 413),
                ({"CONTENT_LENGTH": ""}, 411),
                ({"HTTP_TRANSFER_ENCODING": "chunked"}, 411),
            ):
                with self.subTest(path=path, headers=headers):
                    status, _ = self.request(path, {}, **headers, **{"wsgi.input": body})
                    self.assertEqual(status, expected)
                    self.assertEqual(body.tell(), 0)

    def test_image_limit_allows_multipart_overhead(self):
        image = PNG.ljust(player.MAX_ICON_BYTES, b"x")
        self.assertEqual(self.edit(image=image)[0], 303)
        self.assertEqual(self.edit(image=image + b"x")[0], 400)

    def test_settings_origin_and_referer(self):
        referer = "http://192.168.0.1:8080/settings?edit=2"
        for path in ("/settings", "/settings/2"):
            for origin, fallback in (
                (None, ""), (None, "http://other.example/settings"),
                ("null", referer), ("http://other.example:8080", referer),
                ("http://192.168.0.1:8081", referer), ("https://192.168.0.1:8080", referer),
            ):
                with self.subTest(path=path, origin=origin, fallback=fallback):
                    status, _ = self.request(path, {}, HTTP_ORIGIN=origin, HTTP_REFERER=fallback)
                    self.assertEqual(status, 403)
        edit = {"action": "edit", "name": "Café Radio", "url": "https://radio.example/new"}
        self.assertEqual(self.request("/settings/2", edit, HTTP_ORIGIN=None, HTTP_REFERER=referer)[0], 303)
