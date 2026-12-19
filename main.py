import os
from urllib.parse import urlsplit

import bottle
from bottle import template, run, post, get, static_file, request, redirect, response
from dotenv import load_dotenv

from player import ICONS_DIR, MAX_ICON_BYTES, Player

MAX_SETTINGS_BODY = MAX_ICON_BYTES + 16 * 1024  # Allow for form fields and multipart headers.
ACTION_EDIT = "edit"
ACTION_REMOVE = "remove"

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
    return render_settings(
        add=request.query.get("add") == "1", edit_id=request.query.get("edit")
    )


def render_settings(add=False, edit_id=None, error="", **fields):
    return template(
        "settings",
        stations=mplayer.get_station_list(),
        add=add,
        edit_id=edit_id,
        error=error,
        fields=fields,
        action_edit=ACTION_EDIT,
        action_remove=ACTION_REMOVE,
    )


def web_origin(url):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None:
        raise ValueError("Invalid origin")
    port = parts.port
    if port is None:
        port = 443 if parts.scheme == "https" else 80
    return parts.scheme, parts.hostname, port


def check_settings_request():
    source = request.environ.get("HTTP_ORIGIN", request.environ.get("HTTP_REFERER", ""))
    target = f"{request.environ['wsgi.url_scheme']}://{request.environ.get('HTTP_HOST', '')}"
    try:
        same_origin = web_origin(source) == web_origin(target)
    except ValueError:
        same_origin = False
    if not same_origin:
        bottle.abort(403, "Submit this form from the radio settings page.")

    try:
        size = request.content_length
    except ValueError:
        bottle.abort(400, "Invalid Content-Length.")
    if request.chunked or size < 0:
        bottle.abort(411, "Station forms require a known content length.")
    if size > MAX_SETTINGS_BODY:
        bottle.abort(413, "Station form too large. Choose an image of 1 MB or less.")


@post("/settings")
def save_station():
    check_settings_request()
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

    return render_settings(add=True, name=name, url=url, icon_url=icon_url, error=error)


@post("/settings/<station_id:int>")
def change_station(station_id):
    check_settings_request()
    name = request.forms.getunicode("name", "")
    action = request.forms.get("action")
    url = request.forms.getunicode("url", "")
    icon_url = request.forms.getunicode("icon_url", "")
    clear_icon = request.forms.get("clear_icon") == "1"
    upload = request.files.get("image")
    try:
        if action == ACTION_REMOVE:
            mplayer.remove_station(station_id, name)
        elif action == ACTION_EDIT:
            mplayer.edit_station(
                station_id, name, url, icon_url,
                upload.file if upload and upload.raw_filename else None,
                clear_icon,
            )
        else:
            raise ValueError("Unknown station action.")
    except ValueError as exc:
        response.status = 400
        error = str(exc)
    except OSError:
        response.status = 500
        error = "Could not save the station list."
    else:
        redirect("/settings", 303)

    if not any(
        station["id"] == station_id and station["name"] == name
        for station in mplayer.get_station_list()
    ):
        return render_settings(error=error)
    fields = {}
    if action == ACTION_EDIT:
        fields.update(url=url, icon_url=icon_url, clear_icon=clear_icon)
    return render_settings(edit_id=str(station_id), error=error, **fields)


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
