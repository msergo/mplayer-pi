<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Add station</title>
    <link rel="stylesheet" href="/static/styles.css">
</head>
<body class="settings-page">
    <main class="settings-card">
        <a href="/">← Back to radio</a>
        <h1>Add station</h1>
        <a href="http://nossl.fmstream.org/index.php?c=" target="_blank" rel="noopener">Search FMSTREAM ↗</a>
        % if error:
            <p class="settings-error" role="alert">{{error}}</p>
        % end
        <form method="post" action="/settings">
            <label for="name">Station name</label>
            <input id="name" name="name" value="{{name}}" required>
            <label for="url">Stream URL</label>
            <input type="url" id="url" name="url" value="{{url}}" required>
            <label for="icon_url">Icon URL (optional)</label>
            <input type="url" id="icon_url" name="icon_url" value="{{icon_url}}">
            <button type="submit">Save station</button>
        </form>
    </main>
</body>
</html>
