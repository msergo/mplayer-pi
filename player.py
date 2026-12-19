# credits: https://raw.githubusercontent.com/rikkt0r/mplayer-pi-radio/master/app/player.py

import json
import os
import subprocess
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
from uuid import uuid4


STATIONS_PATH = Path("configs/stations.json")
ICONS_DIR = STATIONS_PATH.parent / "station-icons"
MAX_ICON_BYTES = 1024 * 1024


def validate_web_url(url, label):
    try:
        parts = urlsplit(url)
        if parts.scheme in ("http", "https") and parts.hostname:
            return
    except ValueError:
        pass
    raise ValueError(f"{label} must be a full HTTP or HTTPS URL.")


class IconRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_web_url(newurl, "Icon URL")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_icon(url):
    validate_web_url(url, "Icon URL")
    try:
        with build_opener(IconRedirectHandler()).open(url, timeout=4) as response:
            data = response.read(MAX_ICON_BYTES + 1)
    except (OSError, HTTPException) as exc:
        raise ValueError("Could not download the icon. Check the link or leave it blank.") from exc

    if len(data) > MAX_ICON_BYTES:
        raise ValueError("The icon must be 1 MB or smaller.")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return data, ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return data, ".jpg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return data, ".webp"
    raise ValueError("Use a direct link to a PNG, JPEG or WebP image.")


class Player:
    def __init__(self):
        self.pid = None
        self.process = None
        self._now_playing = "nothing..."
        self._volume_level = 50

        self._stations = json.loads(STATIONS_PATH.read_text(encoding="utf-8"))["stations"]

    def __del__(self):
        self.stop()

    def get_station(self, name):
        return next((station for station in self._stations if station["name"] == name), None)

    def add_station(self, name, url, icon_url=""):
        name, url, icon_url = name.strip(), url.strip(), icon_url.strip()
        if not name:
            raise ValueError("Enter a station name.")
        validate_web_url(url, "Stream URL")

        config = json.loads(STATIONS_PATH.read_text(encoding="utf-8"))
        stations = config["stations"]
        if any(station["name"] == name or station["url"] == url for station in stations):
            raise ValueError("A station with that name or stream URL already exists.")

        station = {
            "name": name,
            "url": url,
            "id": max((station["id"] for station in stations), default=-1) + 1,
            "icon": "",
        }
        icon_path = None
        temp_path = None
        try:
            if icon_url:
                data, extension = download_icon(icon_url)
                ICONS_DIR.mkdir(exist_ok=True)
                destination = ICONS_DIR / f"{uuid4().hex}{extension}"
                with destination.open("xb") as icon_file:
                    icon_path = destination
                    icon_file.write(data)
                station["icon"] = f"/station-icons/{icon_path.name}"

            stations.append(station)
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=STATIONS_PATH.parent, delete=False
            ) as config_file:
                temp_path = Path(config_file.name)
                json.dump(config, config_file, ensure_ascii=False, indent=2)
                config_file.write("\n")
            temp_path.replace(STATIONS_PATH)
        except Exception:
            if icon_path is not None:
                icon_path.unlink(missing_ok=True)
            raise
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

        self._stations = stations

    def get_active_station(self):
        return self._now_playing

    def get_station_list(self):
        return sorted(self._stations, key=lambda x: x["id"], reverse=False)

    def play(self, station_name):
        if self.pid:
            if self.get_active_station() == station_name:
                self.stop()
                return

            self.stop()

        self._now_playing = station_name

        player_args = os.getenv("PLAYER_ARGS").split(" ")
        station = self.get_station(station_name)

        if not station:
            print("Station not found")

        if player_args[0] == "mplayer" and station["url"].endswith(".m3u8"):
            player_args.append("-playlist")

        player_args.append(station["url"])

        self.process = subprocess.Popen(
            player_args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
        )
        self.pid = self.process.pid

        return

    def stop(self):
        if self.pid:
            os.kill(self.pid, 9)  # 9 = SIGKILL
        self.pid = None
        self._now_playing = "nothing..."

    def change_volume_level(self, action):
        if action == "increase":
            self._volume_level = self._volume_level + 10
        elif action == "decrease":
            self._volume_level = self._volume_level - 10

        os.system(os.getenv("VOLUME_LEVEL_COMMAND") + str(self._volume_level) + " &")

    def get_volume_level(self):
        return self._volume_level
