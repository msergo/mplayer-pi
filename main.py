import os

import bottle
from bottle import template, run, post, get, static_file, request, redirect, response
from dotenv import load_dotenv

from player import ICONS_DIR, Player

load_dotenv()
mplayer = Player()
bottle.TEMPLATES.clear()


@get("/static/<filename>")
def serve_static_file(filename):
    return static_file(filename, root="static/")


@get("/station-icons/<filename>")
def serve_station_icon(filename):
    return static_file(filename, root=str(ICONS_DIR))


@get("/settings")
def settings():
    return template("settings", name="", url="", icon_url="", error="")


@post("/settings")
def save_station():
    name = request.forms.getunicode("name", "")
    url = request.forms.getunicode("url", "")
    icon_url = request.forms.getunicode("icon_url", "")
    try:
        mplayer.add_station(name, url, icon_url)
    except ValueError as exc:
        response.status = 400
        error = str(exc)
    except OSError:
        response.status = 500
        error = "Could not save the station. Check the config directory permissions."
    else:
        redirect("/", 303)

    return template("settings", name=name, url=url, icon_url=icon_url, error=error)


@get("/")
def index():
    stations = mplayer.get_station_list()
    now_playing = mplayer.get_active_station()
    volume_level = mplayer.get_volume_level()

    return template(
        "index_template",
        now_playing=now_playing,
        stations=stations,
        volume_level=volume_level,
    )


@post("/play")
def play():
    body = request.json
    try:
        name = body["name"]
        mplayer.play(name)
    except Exception as err:
        print("Error: {0}".format(err))
        return template("<b>what a bummer!")

    redirect("/")


@post("/change-volume")
def change_volume():
    body = request.json
    action = body["action"]

    mplayer.change_volume_level(action)


if __name__ == "__main__":
    run(host="0.0.0.0", port=os.getenv("PORT"))
