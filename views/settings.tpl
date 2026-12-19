<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Stations</title>
    <link rel="stylesheet" href="/static/styles.css">
</head>
<body class="settings-page">
    <main class="settings-card">
        <a href="/">← Back to radio</a>
        <div class="settings-row">
            <h1>{{"Add station" if add else "Stations"}}</h1>
            % if add:
                <a href="/settings">Back to stations</a>
            % else:
                <a href="/settings?add=1">+ Add station</a>
            % end
        </div>
        % if error:
            <p class="settings-error" role="alert">{{error}}</p>
        % end
        % if add:
            <a href="http://nossl.fmstream.org/index.php?c=" target="_blank" rel="noopener">Search FMSTREAM ↗</a>
            <form method="post" action="/settings">
                <label for="name">Station name</label>
                <input id="name" name="name" value="{{fields.get('name', '')}}" required>
                <label for="url">Stream URL</label>
                <input type="url" id="url" name="url" value="{{fields.get('url', '')}}" required>
                <label for="icon_url">Icon URL (optional)</label>
                <input type="url" id="icon_url" name="icon_url" value="{{fields.get('icon_url', '')}}">
                <button type="submit">Save station</button>
            </form>
        % else:
            % if not stations:
                <p>No stations yet.</p>
            % end
            % for station in stations:
                % editing = str(station["id"]) == edit_id
                <section id="station-{{station['id']}}" class="settings-station">
                    <div class="settings-row">
                        <div class="settings-station-title">
                            % if station.get("icon"):
                                <img src="{{station['icon']}}" alt="" width="40" height="40">
                            % end
                            <span>{{station["name"]}}</span>
                        </div>
                        % if editing:
                            <a href="/settings">Close</a>
                        % else:
                            <a href="/settings?edit={{station['id']}}#station-{{station['id']}}">Edit</a>
                        % end
                    </div>
                    % if editing:
                        <div class="settings-edit">
                            <form id="edit-station" method="post" action="/settings/{{station['id']}}" enctype="multipart/form-data">
                                <input type="hidden" name="action" value="{{action_edit}}">
                                <input type="hidden" name="name" value="{{station['name']}}">
                                <label for="url">Stream URL</label>
                                <input type="url" id="url" name="url" value="{{fields.get('url', station['url'])}}" required>
                                <label for="image">Station image (optional)</label>
                                <input type="file" id="image" name="image" accept="image/png,image/jpeg,image/webp">
                                <label for="icon_url">Or paste an image URL</label>
                                <input type="url" id="icon_url" name="icon_url" value="{{fields.get('icon_url', '')}}">
                                % if station.get("icon"):
                                    <label><input type="checkbox" name="clear_icon" value="1" {{'checked' if fields.get('clear_icon') else ''}}> Clear image</label>
                                % end
                            </form>
                            <div class="settings-actions">
                                <button type="submit" form="edit-station">Save changes</button>
                                <form method="post" action="/settings/{{station['id']}}" data-name="{{station['name']}}"
                                    onsubmit="return confirm('Remove ' + this.dataset.name + '?')">
                                    <input type="hidden" name="action" value="{{action_remove}}">
                                    <input type="hidden" name="name" value="{{station['name']}}">
                                    <button class="settings-remove" type="submit">Remove station</button>
                                </form>
                            </div>
                        </div>
                    % end
                </section>
            % end
        % end
    </main>
</body>
</html>
